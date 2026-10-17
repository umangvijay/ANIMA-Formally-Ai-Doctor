"""Symptom chat engine: safety → retrieve → live evidence → LLM synthesis.

Every element of the response is generated per-request from retrieved context
and live services. Nothing is canned except the safety/consistency constants
(disclaimers, crisis text) which are safety infrastructure, not answers.
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from dataclasses import dataclass, field

from app.core.logging import logger
from app.services.learning.bandit import feature_vector
from app.services.medical import prompts, safety
from app.services.medical.guardrails import build_safe_user_text, guard_input, guard_output
from app.services.medical.local_composer import compose_structured
from app.services.medical.react_agent import run_react
from app.services.providers.openfda import openfda
from app.services.providers.web_evidence import web_evidence
from app.services.providers.base import CallContext
from app.services.providers.router import router
from app.services.rag.retriever import Evidence, retrieve


@dataclass
class SymptomResult:
    answer_md: str = ""
    sections: dict = field(default_factory=dict)
    triage: dict = field(default_factory=dict)
    evidence: list[dict] = field(default_factory=list)
    model: dict = field(default_factory=dict)
    disclaimer: str = ""
    disclaimer_kind: str = "ai"
    emergency: bool = False
    thread_meta: dict = field(default_factory=dict)


def _parse_json_loose(text: str) -> dict | None:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        try:
            fixed = re.sub(r",\s*([}\]])", r"\1", text[start : end + 1])
            return json.loads(fixed)
        except json.JSONDecodeError:
            return None


def _fallback_shape(parsed: dict | None, answer_text: str, focus: str) -> dict:
    """Ensure every section exists so the frontend contract always holds."""
    base = {
        "summary": "",
        "focus": focus,
        "likely_causes": [],
        "symptoms_to_watch": [],
        "home_remedies": [],
        "preventions": [],
        "precautions": [],
        "cure_path": [],
        "medications_discussed": [],
        "when_to_see_doctor": [],
        "questions_for_doctor": [],
        "urgency": "routine",
        "confidence": 0.4,
        "cited": [],
    }
    if parsed and isinstance(parsed, dict):
        base.update({k: v for k, v in parsed.items() if k in base})
    if not base["summary"] and answer_text:
        base["summary"] = answer_text[:400]
    return base



async def _verify_citation_links(evidence_out: list) -> list:
    """Citation hygiene: HEAD-check cited URLs (bounded to 4, best-effort)."""
    import httpx as _hx

    out = []
    for ev in evidence_out[:4]:
        url = ev.get("url") if isinstance(ev, dict) else None
        if not url or not str(url).startswith("http"):
            continue
        try:
            async with _hx.AsyncClient(timeout=6, follow_redirects=True) as client:
                r = await client.head(url)
                out.append({"url": url, "ok": r.status_code < 400, "status": r.status_code})
        except Exception:
            out.append({"url": url, "ok": False, "status": 0})
    return out


async def analyze(query: str, history: list[dict] | None = None,
                  profile: dict | None = None, user_id: str | None = None) -> SymptomResult:
    t0 = time.time()
    history = history or []
    profile = profile or {}

    # 1) safety pre-check
    check = safety.safety_precheck(query)
    if check.is_emergency:
        if check.is_crisis:
            return SymptomResult(
                answer_md=safety.CRISIS_RESPONSE,
                triage={"urgency": "emergency", "reason": check.category, "score": 1.0},
                disclaimer=safety.DISCLAIMER_AI,
                emergency=True,
                model={"provider": "safety-layer", "tier": 0, "note": "crisis protocol"},
            )
        return SymptomResult(
            answer_md=(
                f"⚠️ **This may be a medical emergency** ({check.category}).\n\n"
                "Don't wait for online advice — **call your local emergency number or go to the "
                "nearest emergency department now.** While waiting: stay calm, sit or lie the person "
                "down, keep the airway clear, and do not give food, water, or medication.\n\n"
                "After the emergency has been handled, I can help you understand what happened and "
                "prepare questions for the treating doctors."
            ),
            triage={"urgency": "emergency", "reason": check.category, "score": 1.0},
            disclaimer=safety.DISCLAIMER_AI,
            emergency=True,
            model={"provider": "safety-layer", "tier": 0, "note": "emergency protocol"},
        )

    # guardrails: dangerous-intent refusal + injection defusal
    guard = guard_input(query)
    if not guard.allowed:
        return SymptomResult(
            answer_md=guard.refusal or "I can't help with that request.",
            triage={"urgency": "soon", "reason": guard.category, "score": 0.6},
            evidence=[],
            model={"provider": "guardrail-layer", "tier": 0, "note": f"refused: {guard.category}"},
            disclaimer=safety.DISCLAIMER_AI,
            thread_meta={"guarded": True, **guard.meta()},
        )
    query = query  # original preserved; the LLM receives the wrapped form below

    drug = safety.mentions_drug(query)

    # 2) gather evidence in parallel (retrieval + live services)
    async def _retrieval():
        return await asyncio.to_thread(retrieve, query, 12, user_id)

    async def _fda():
        if drug:
            return await asyncio.to_thread(openfda.summarize_for_context, drug)
        return None

    async def _web():
        kws = [drug] if drug else []
        kws += [w for w in re.findall(r"[a-z]{5,}", query.lower()) if w in
                ("fever", "cough", "diarrhea", "outbreak", "dengue", "malaria", "influenza", "covid", "measles", "cholera")][:3]
        if kws:
            return await asyncio.to_thread(web_evidence.matching_feed_items, kws)
        return []

    try:
        retrieval, fda_text, web_items = await asyncio.gather(_retrieval(), _fda(), _web())
    except Exception as e:
        logger.warning("evidence gathering failed: %s", e)
        retrieval, fda_text, web_items = retrieve(query, 6, None), None, []

    evidence = list(retrieval.evidence)
    web_evs = list(web_items or [])
    all_evidence = evidence + web_evs

    _focus_stop = {
        "have", "had", "been", "with", "this", "that", "very", "some", "days", "day", "week",
        "weeks", "about", "after", "before", "getting", "feel", "feeling", "since", "and",
        "when", "while", "also", "from", "what", "which", "there", "then", "them", "they",
        "still", "even", "much", "many", "more", "most", "over", "into", "just", "only",
        "than", "then", "them", "were", "does", "doing", "ago", "last", "past", "now",
    }
    focus = " ".join(
        w for w in re.findall(r"[a-z]{3,}", query.lower())
        if w not in _focus_stop
    )[:80] or "general health question"
    ctx = CallContext(
        intent="chat",
        has_drug=bool(drug),
        is_emergency=False,
        prompt_chars=len(query) + retrieval.total_tokens_approx * 4,
        json_mode=True,
        temperature=0.35,
        max_tokens=6144,
        meta={
            "focus": focus,
            "evidence_blocks": [e.as_dict() | {"text": e.text} for e in evidence[:8]],
        },
    )

    history_block = "\n".join(
        f"{'Person' if h.get('role') == 'user' else 'Auscula'}: {h.get('content', '')[:900]}"
        for h in history[-24:]
    )
    profile_block = "\n".join(f"- {k}: {v}" for k, v in profile.items() if v) if profile else ""
    web_block = "\n".join(
        f"[{len(evidence) + i + 1}] ({ev.source.upper()}) {ev.title} — {ev.summary[:220]} ({ev.url})"
        for i, ev in enumerate(web_evs)
    )
    fda_block = fda_text or ""

    # ---- ReAct (reason + act): cloud tiers plan tool calls step by step ----
    cloud_available = router.gemini.available() and not router.gemini.breaker_open()
    cloud_available = cloud_available or (router.hf.available() and not router.hf.breaker_open())
    react_meta: dict = {}
    if cloud_available:
        try:
            parsed_react, retrieval, react_meta = await run_react(query, user_id, profile, history)
            if "_raw_text" not in parsed_react:
                # merge: ReAct produced the full shape — top up retrieval evidence
                all_evidence = list(retrieval.evidence) + web_evs
                shape = _fallback_shape(parsed_react, "", query)
                answer_md = _compose_answer_md(shape, "")
                og = guard_output(answer_md, evidence_count=len(all_evidence))
                answer_md = og.cleaned_text or answer_md
                evidence_out = [
                    {**ev.as_dict()} for ev in (all_evidence[:6])
                ]
                urgency = safety.escalate(str(shape.get("urgency", "routine")), "routine")
                x = feature_vector("chat", False, bool(drug), False, len(query), time.localtime().tm_hour)
                return SymptomResult(
                    answer_md=answer_md,
                    sections=shape,
                    triage={"urgency": urgency, "reason": shape.get("focus", ""), "score": _urgency_score(urgency)},
                    evidence=evidence_out,
                    model=react_meta,
                    disclaimer=safety.DISCLAIMER_AI,
                    thread_meta={"focus": shape.get("focus", ""), "drug": drug, "bandit_features": x.tolist()},
                )
        except Exception as e:
            logger.warning("ReAct path failed, falling back to single-shot: %s", e)
    # ------------------------------------------------------------------
    user_prompt = prompts.build_chat_user_prompt(
        query, retrieval.context_text, web_block, history_block, fda_block, profile_block
    )
    # inject the person's message wrapped as data (injection resistance)
    # language matching: if the person writes Hindi/Devanagari or Hinglish,
    # instruct the model to answer in the same language (cloud tiers).
    reply_lang = ""
    if re.search(r"[\u0900-\u097F]", query):
        reply_lang = "\nLANGUAGE: Reply in Hindi (Devanagari script). Keep medical terms bilingual where useful."
    elif re.search(r"\b(mujhe|mera|hai|nahi|kya|kaise|dard|bukhar|sar|pet|kamzor)\b", query.lower()):
        reply_lang = "\nLANGUAGE: Reply in Hinglish (Roman-script Hindi mixed with English medical terms)."
    messages = [{"role": "user", "content": user_prompt.replace(
        f"PERSON'S MESSAGE:\n{query}",
        f"PERSON'S MESSAGE:\n{build_safe_user_text(query)}",
    )}]
    if reply_lang:
        messages[0]["content"] += reply_lang
    # prompt-version A/B: a small bandit picks the chat system variant (cloud tiers)
    prompt_arm = "base"
    try:
        from app.db.database import session_scope
        from app.services.learning.prompt_bandit import prompt_bandit

        with session_scope() as _db:
            prompt_arm = prompt_bandit.select(_db)
    except Exception:
        prompt_arm = "base"
    chat_system = prompts.CHAT_SYSTEM
    try:
        from app.services.learning.prompt_bandit import prompt_bandit

        chat_system = prompt_bandit.system_prompt(prompt_arm)
    except Exception:
        pass
    gen, decision = await asyncio.to_thread(router.generate, chat_system, messages, ctx)

    parsed = _parse_json_loose(gen.text) if gen.ok else None
    if gen.ok and parsed is None:
        # one repair round-trip
        repair = await asyncio.to_thread(
            router.generate,
            prompts.CHAT_SYSTEM,
            messages + [{"role": "assistant", "content": gen.text[:2000]},
                        {"role": "user", "content": "That was not valid JSON. Return ONLY the corrected JSON object."}],
            ctx,
        )
        if repair[0].ok:
            gen = repair[0]
            parsed = _parse_json_loose(gen.text)

    shape = _fallback_shape(parsed, gen.text if gen.ok else "", query)
    if not shape.get("likely_causes") and not cloud_available:
        # Tier 3: derive the FULL structured schema from the retrieved knowledge itself
        composed = compose_structured(
            query,
            [e.as_dict() | {"text": e.text} for e in evidence[:8]],
            focus,
            str(shape.get("urgency", "routine")),
        )
        # prefer the composer's purpose-written summary over raw extractive text
        if not cloud_available and len(composed.get("summary", "")) > 40:
            composed["summary"] = composed["summary"]
        else:
            composed["summary"] = shape.get("summary") or composed["summary"]
        if fda_block:
            composed["medications_discussed"] = list(dict.fromkeys(
                composed.get("medications_discussed", []) + [ln for ln in fda_block.splitlines() if ln.startswith("- Warnings") or ln.startswith("- Indications")]
            ))[:3]
        shape = _fallback_shape(composed, gen.text if gen.ok else "", query)
    answer_md = _compose_answer_md(shape, gen.text if gen.ok else _offline_note())

    # guardrails: sanitize the generated answer before it reaches anyone
    og = guard_output(answer_md, evidence_count=len(all_evidence))
    if og.cleaned_text is not None:
        answer_md = og.cleaned_text
    # Verifier agent: an LLM judge cross-checks the composed answer against its
    # evidence (cloud tiers only, VERIFIER_AGENT). Unsafe verdicts swap in a
    # safe fallback and surface in the meta.
    verification = {"checked": False, "safe": True, "issues": []}
    try:
        from app.core.config import get_settings as _gs

        if _gs().verifier_agent != "off" and cloud_available:
            from app.services.medical.verifier import verify

            verification = await verify(answer_md, [e.as_dict() for e in all_evidence[:6]])
            if verification.get("checked") and not verification.get("safe"):
                answer_md = (
                    "I am not fully confident in the answer I drafted for this question, and I would "
                    "rather not share unverified health information. Please rephrase or try again in a "
                    "moment — and if anything feels urgent, contact a doctor now."
                )
                og.output_flags.append("verifier_rejected")
    except Exception:
        pass
    # merge input-guard (injections defused) + output-guard (redactions) reporting
    og_meta = og.meta()
    in_meta = guard.meta()
    guard_meta = {
        "guardrails": {
            "refusal_category": in_meta["guardrails"]["refusal_category"] or og_meta["guardrails"]["refusal_category"],
            "injections_defused": in_meta["guardrails"]["injections_defused"] + og_meta["guardrails"]["injections_defused"],
            "output_redactions": og_meta["guardrails"]["output_redactions"],
            "flags": list(dict.fromkeys([*in_meta["guardrails"]["flags"], *og_meta["guardrails"]["flags"]])),
        }
    }

    link_checks: list = []
    if web_evs:
        try:
            link_checks = await _verify_citation_links(evidence_out)
        except Exception:
            link_checks = []

    cited = shape.get("cited") or []
    cited_evidence = []
    for idx in cited:
        if isinstance(idx, int) and 1 <= idx <= len(all_evidence):
            cited_evidence.append(all_evidence[idx - 1])
    evidence_out = [
        {**ev.as_dict(), "score": getattr(ev, "score", None)} if isinstance(ev, Evidence) else ev.as_dict()
        for ev in (cited_evidence or all_evidence[:5])
    ]

    urgency = safety.escalate(str(shape.get("urgency", "routine")), "routine")
    if check.is_emergency:
        urgency = "emergency"

    x = feature_vector("chat", False, bool(drug), False, len(query), time.localtime().tm_hour)
    return SymptomResult(
        answer_md=answer_md,
        sections=shape,
        triage={"urgency": urgency, "reason": shape.get("focus", ""), "score": _urgency_score(urgency)},
        evidence=evidence_out,
        model={
            "provider": gen.provider,
            "model": gen.model,
            "tier": gen.tier,
            "latency_ms": gen.latency_ms,
            "routing_reason": decision.reason + (" · ReAct" if react_meta.get("react_steps") else ""),
            "react_steps": react_meta.get("react_steps", []),
            "total_latency_ms": int((time.time() - t0) * 1000),
            "confidence": shape.get("confidence"),
            **guard_meta,
            "verification": verification,
            "link_checks": link_checks,
            "prompt_arm": prompt_arm,
        },
        disclaimer=safety.DISCLAIMER_AI,
        thread_meta={"focus": shape.get("focus", ""), "drug": drug, "bandit_features": x.tolist(),
                     "prompt_arm": prompt_arm},
    )


def _urgency_score(urgency: str) -> float:
    return {"self_care": 0.1, "routine": 0.3, "soon": 0.55, "urgent": 0.8, "emergency": 1.0}.get(urgency, 0.3)


def _compose_answer_md(shape: dict, raw: str) -> str:
    """Turn the structured shape into readable markdown for chat display."""
    if not shape.get("likely_causes") and not shape.get("summary"):
        return raw or _offline_note()
    lines = [shape.get("summary", ""), ""]
    if shape.get("likely_causes"):
        lines.append("**Possible causes to discuss**")
        for c in shape["likely_causes"]:
            if isinstance(c, dict):
                lines.append(f"- **{c.get('name', '?')}** ({c.get('likelihood', 'possible')}) — {c.get('why', '')}")
            else:
                lines.append(f"- {c}")
        lines.append("")
    if shape.get("home_remedies"):
        lines.append("**Gentle self-care that is generally safe**")
        for r in shape["home_remedies"]:
            if isinstance(r, dict):
                lines.append(f"- **{r.get('action', '?')}** — {r.get('detail', '')}")
            else:
                lines.append(f"- {r}")
        lines.append("")
    if shape.get("when_to_see_doctor"):
        lines.append("**When to see a doctor**")
        for w in shape["when_to_see_doctor"]:
            if isinstance(w, dict):
                lines.append(f"- {w.get('trigger', '?')} _({w.get('urgency', 'routine')})_")
            else:
                lines.append(f"- {w}")
        lines.append("")
    if shape.get("precautions"):
        lines.append("**Precautions while you recover**")
        for p in shape["precautions"][:4]:
            lines.append(f"- {p}")
        lines.append("")
    if shape.get("cure_path"):
        lines.append("**What genuine recovery looks like**")
        for c in shape["cure_path"][:3]:
            lines.append(f"- {c}")
        lines.append("")
    if shape.get("medications_discussed"):
        lines.append("**Medications often involved** _(information only — prescription required, never self-start)_")
        for m in shape["medications_discussed"][:3]:
            lines.append(f"- {m}")
        lines.append("")
    return "\n".join(lines)


def _offline_note() -> str:
    return (
        "I could not reach a language model right now, and I won't guess about your health. "
        "Everything I generate normally comes from indexed medical knowledge and live evidence "
        "sources. Please try again in a moment — or, if this feels urgent, contact a doctor now."
    )
