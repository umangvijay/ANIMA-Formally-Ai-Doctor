"""ReAct agent (Reason + Act) — the LLM iteratively chooses tools, observes
results, then answers.

Tools available to the agent:
  - retrieve_knowledge(query, k)   → medical index + the user's own reports
  - patient_history()              → prior reports/trends summary
  - openfda_drug(drug)             → live FDA label + adverse-event context
  - web_evidence(topics)           → WHO/CDC outbreak + CDC newsroom matches
  - pubmed_search(query)           → recent literature

Loop (max MAX_STEPS):
  LLM → {thought, action, action_input} → tool execution → observation appended
  until action == "final" (or the step budget runs out) → final synthesis with
  all observations as context, still going through the TierRouter + guardrails.

On Tier 3 (no cloud LLM) the agent loop is skipped — tool calls are all
pre-executed and the structured local composer answers directly, so offline
users keep the same rich output shape.
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from dataclasses import dataclass, field

from app.core.logging import logger
from app.services.medical import prompts
from app.services.medical.guardrails import guard_output
from app.services.providers import openfda, web_evidence
from app.services.providers.base import CallContext
from app.services.providers.router import router
from app.services.rag.retriever import Evidence, retrieve

MAX_STEPS = 4

TOOLS_SPEC = """You have these tools:
- retrieve_knowledge: search the indexed medical knowledge + the user's own prior reports. {"query": "...", "k": 8}
- patient_history: summarize the user's prior reports and trends (no arguments: {})
- openfda_drug: live FDA label, warnings and adverse events for a medication. {"drug": "name"}
- web_evidence: current WHO/CDC outbreak and health-news items matching topics. {"topics": ["dengue", ...]}
- pubmed_search: recent PubMed literature for a query. {"query": "..."}
- final: produce the answer now. {}

Decide like a clinician-researcher: usually 1-3 tool calls are enough.
Respond with STRICT JSON only:
{"thought": "one sentence reasoning", "action": "tool_name", "action_input": {...}}
When you have enough evidence: {"thought": "...", "action": "final", "action_input": {}}"""


@dataclass
class AgentTrace:
    steps: list[dict] = field(default_factory=list)

    def add(self, thought: str, action: str, detail: str):
        self.steps.append({"thought": thought[:220], "action": action, "detail": detail[:220]})

    def as_playbook(self) -> str:
        if not self.steps:
            return ""
        lines = ["AGENT REASONING SO FAR:"]
        for i, s in enumerate(self.steps, 1):
            lines.append(f"Step {i}: thought: {s['thought']}")
            lines.append(f"  action: {s['action']} → {s['detail']}")
        return "\n".join(lines)


def _parse_action(text: str) -> dict | None:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.S)
    s, e = text.find("{"), text.rfind("}")
    if s == -1 or e <= s:
        return None
    try:
        data = json.loads(text[s : e + 1])
        if isinstance(data, dict) and "action" in data:
            return data
    except json.JSONDecodeError:
        pass
    return None


# ------------------------------------------------------------------ tools
async def tool_retrieve(query: str, k: int = 8, user_id: str | None = None):
    r = await asyncio.to_thread(retrieve, query, k or 8, user_id)
    blocks = [f"[{i}] ({e.kind}:{e.source}) {e.text[:420]}" for i, e in enumerate(r.evidence, 1)]
    return r, "\n".join(blocks)[:6000] or "No strong match in the index."


async def tool_patient_history(user_id: str | None):
    if not user_id:
        return "No patient history available (anonymous session)."
    from app.services.medical.report_engine import _history_block

    block = await asyncio.to_thread(_history_block, user_id, "")
    return block or "No prior reports uploaded."


async def tool_openfda(drug: str):
    summary = await asyncio.to_thread(openfda.summarize_for_context, drug)
    return summary or f"No FDA label data found for '{drug}'."


async def tool_web(topics: list[str]):
    items = await asyncio.to_thread(web_evidence.matching_feed_items, topics or [])
    if not items:
        return "No current WHO/CDC items matched those topics."
    return "\n".join(f"({e.source.upper()}) {e.title} — {e.summary[:160]}" for e in items[:5])


async def tool_pubmed(query: str):
    items = await asyncio.to_thread(web_evidence.pubmed_search, query, 3)
    if not items:
        return "No recent PubMed results."
    return "\n".join(f"{e.title} ({e.published})" for e in items)


# ------------------------------------------------------------------ agent
async def run_react(
    query: str,
    user_id: str | None,
    profile: dict,
    history: list[dict],
) -> tuple[dict, Evidence, dict]:
    """Returns (final_shape, retrieval_for_citations, agent_meta)."""
    t0 = time.time()
    trace = AgentTrace()
    observations: list[str] = []
    retrieval = None
    chosen_evidence: list[Evidence] = []

    profile_block = "\n".join(f"- {k}: {v}" for k, v in (profile or {}).items() if v)
    history_block = "\n".join(
        f"{'Person' if h.get('role') == 'user' else 'Auscula'}: {h.get('content', '')[:300]}"
        for h in (history or [])[-6:]
    )

    messages: list[dict] = [
        {
            "role": "user",
            "content": (
                f"PERSON CONTEXT:\n{profile_block or 'None provided.'}\n\n"
                f"CONVERSATION SO FAR:\n{history_block or 'New conversation.'}\n\n"
                f"PERSON'S MESSAGE:\n{query}\n\n{TOOLS_SPEC}"
            ),
        }
    ]

    ctx = CallContext(intent="chat", json_mode=True, temperature=0.2, max_tokens=500)

    for step in range(MAX_STEPS):
        gen, decision = await asyncio.to_thread(
            router.generate,
            "You are the Auscula ReAct planner. Output ONLY the strict JSON action object.",
            messages,
            ctx,
        )
        if not gen.ok:
            trace.add("planner unavailable", "abort", gen.error or "")
            break
        action = _parse_action(gen.text)
        if action is None:
            trace.add("unparseable action", "abort", gen.text[:120])
            break

        thought = str(action.get("thought", ""))
        act = str(action.get("action", "final"))
        payload = action.get("action_input") or {}

        if act == "final":
            trace.add(thought, "final", "moving to synthesis")
            break

        try:
            if act == "retrieve_knowledge":
                retrieval, obs = await tool_retrieve(str(payload.get("query", query)), int(payload.get("k", 8)), user_id)
                if retrieval.evidence:
                    chosen_evidence = retrieval.evidence
            elif act == "patient_history":
                obs = await tool_patient_history(user_id)
            elif act == "openfda_drug":
                obs = await tool_openfda(str(payload.get("drug", "")))
            elif act == "web_evidence":
                obs = await tool_web(list(payload.get("topics", [])))
            elif act == "pubmed_search":
                obs = await tool_pubmed(str(payload.get("query", query)))
            else:
                obs = f"Unknown tool '{act}'. Available: retrieve_knowledge, patient_history, openfda_drug, web_evidence, pubmed_search, final."
        except Exception as e:
            obs = f"Tool error: {e}"

        trace.add(thought, act, obs[:200])
        observations.append(f"OBSERVATION ({act}):\n{obs[:3500]}")
        messages.append({"role": "assistant", "content": gen.text[:800]})
        messages.append({"role": "user", "content": f"OBSERVATION:\n{obs[:3500]}\n\nNext thought+action, or \"final\" when ready."})

    # ---------------- synthesis: single strong generation with all context
    synth_ctx = CallContext(intent="chat", json_mode=True, temperature=0.35, max_tokens=4096)
    if retrieval is None:
        retrieval, _ = await tool_retrieve(query, 12, user_id)
        chosen_evidence = retrieval.evidence

    web_block = ""
    fda_block = ""
    for obs in observations:
        if obs.startswith("OBSERVATION (web_evidence)"):
            web_block += obs + "\n"
        elif obs.startswith("OBSERVATION (openfda_drug)"):
            fda_block += obs + "\n"

    user_prompt = prompts.build_chat_user_prompt(
        query, retrieval.context_text, web_block, history_block, fda_block, profile_block
    )
    if trace.steps:
        user_prompt = trace.as_playbook() + "\n\n" + user_prompt

    gen, decision = await asyncio.to_thread(
        router.generate,
        prompts.CHAT_SYSTEM,
        [{"role": "user", "content": user_prompt}],
        synth_ctx,
    )
    from app.services.medical.symptom_engine import _parse_json_loose

    parsed = _parse_json_loose(gen.text) if gen.ok else None

    og = guard_output(gen.text if gen.ok else "", evidence_count=len(chosen_evidence))
    agent_meta = {
        "provider": gen.provider,
        "model": gen.model,
        "tier": gen.tier,
        "routing_reason": decision.reason + " · ReAct",
        "react_steps": [
            {"thought": s["thought"], "action": s["action"]} for s in trace.steps
        ],
        "tools_used": [s["action"] for s in trace.steps],
        "total_latency_ms": int((time.time() - t0) * 1000),
        **og.meta(),
    }
    if parsed:
        return parsed, retrieval, agent_meta
    # synthesis failed to produce JSON → hand back the raw (guarded) text for fallback handling
    return {"_raw_text": og.cleaned_text or gen.text}, retrieval, agent_meta
