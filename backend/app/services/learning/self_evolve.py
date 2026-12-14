"""Self-evolving knowledge loop.

Because new diseases emerge, the system periodically:
  1. Pulls WHO Disease Outbreak News + CDC newsroom + PubMed for fresh topics.
  2. Detects *novelty* — embeds each item and compares against the centroid of
     previously-ingested knowledge. High-novelty items become EmergingTopic
     records and are flagged on the Status UI.
  3. Ingests everything into the vector index so chat/report answers can use
     the latest knowledge without redeploying the product.

Runs as a daemon thread every EVOLVE_INTERVAL_MINUTES (default 6h); also
triggerable via CLI or API.
"""
from __future__ import annotations

import json
from app.services.learning.worker import BackgroundWorker
import time

import numpy as np

from app.core.config import get_settings
from app.core.logging import logger
from app.db.database import session_scope
from app.db.models import EmergingTopic, HealthEvent
from app.services.providers.openfda import openfda
from app.services.providers.web_evidence import web_evidence
from app.services.rag import store
from app.services.rag.embeddings import embeddings
from app.services.rag.indexer import indexer


def _knowledge_centroid() -> np.ndarray | None:
    try:
        col = store.get_collection()
        n = col.count()
        if n < 10:
            return None
        import random

        sample = min(200, n)
        # chroma includes embeddings on get when requested
        res = col.get(include=["embeddings"], limit=sample, offset=random.randint(0, max(0, n - sample)))
        embs = res.get("embeddings")
        if embs is None or len(embs) == 0:
            return None
        arr = np.array(embs, dtype=float)
        if arr.ndim == 3:
            arr = arr.reshape(arr.shape[0], -1)
        return arr.mean(axis=0)
    except Exception as e:
        logger.debug("centroid failed: %s", e)
        return None


def _enrich_topics(novel: list[dict]) -> None:
    """LLM-structured extraction for novel items: prevention, treatment, status.

    Turns raw feed text into the schema patients can read. Cloud-only — on
    Tier 3 the raw summary is kept (the composer answers from indexed text
    anyway). Every extraction passes the output guardrails. Best-effort: any
    failure keeps the original summary."""
    try:
        from app.services.medical.guardrails import guard_output
        from app.services.medical.symptom_engine import _parse_json_loose
        from app.services.providers.base import CallContext
        from app.services.providers.router import router

        cloud = (router.gemini.available() and not router.gemini.breaker_open()) or (
            router.hf.available() and not router.hf.breaker_open()
        )
        if not cloud:
            return
        system = (
            "You are a medical literature analyst. From the SOURCE material only, extract a compact "
            "structured brief for a patient-facing knowledge base. Never invent facts; if the source "
            "does not cover a field, use an empty list or empty string. Return ONLY JSON."
        )
        for item in novel[:5]:
            try:
                ctx = CallContext(intent="extract", json_mode=True, temperature=0.1, max_tokens=700)
                prompt = (
                    "SOURCE:\n<source>\n" + item["content"][:2000] + "\n</source>\n\n"
                    'Extract JSON: {"what_it_is": str, "watch_for": [str], "prevention": [str], '
                    '"treatment": [str], "status": str} — grounded ONLY in the source.'
                )
                gen, _ = router.generate(system, [{"role": "user", "content": prompt}], ctx)
                if not gen.ok:
                    continue
                parsed = _parse_json_loose(gen.text)
                if not isinstance(parsed, dict):
                    continue
                og = guard_output(json.dumps(parsed), evidence_count=1)
                data = json.loads(og.cleaned_text or "{}")

                def _lst(k: str) -> str:
                    vals = [str(v)[:90] for v in (data.get(k) or []) if str(v).strip()]
                    return ", ".join(vals[:4])

                what = str(data.get("what_it_is") or "").strip()
                lines = [what] if what else []
                for key, label in (("watch_for", "Watch for"), ("prevention", "Prevention"),
                                   ("treatment", "Treatment under study")):
                    if _lst(key):
                        lines.append(f"{label}: {_lst(key)}")
                status = str(data.get("status") or "").strip()
                if status:
                    lines.append(f"Status: {status[:160]}")
                if len(lines) > 1:
                    item["summary"] = "\n".join(lines)[:480]
                    item["structured"] = True
            except Exception as e:
                logger.debug("enrich one topic failed: %s", e)
    except Exception as e:
        logger.debug("enrichment unavailable: %s", e)


def run_evolution() -> dict:
    t0 = time.time()
    centroid = _knowledge_centroid()
    items: list[dict] = []
    for ev in web_evidence.who_outbreaks(30) + web_evidence.cdc_news(30):
        items.append({"title": ev.title, "content": f"{ev.title}\n\n{ev.summary}", "url": ev.url,
                      "source": ev.source, "kind": "web"})
    for topic in ("new infectious disease", "novel virus outbreak", "emerging pathogen",
                  "influenza variant", "drug resistant infection"):
        for ev in web_evidence.pubmed_search(topic, 3):
            items.append({"title": ev.title, "content": f"{ev.title}\n{ev.summary}", "url": ev.url,
                          "source": "pubmed", "kind": "web"})
    # medicines & surgery-techniques watcher: ClinicalTrials.gov (no key needed)
    for topic in ("new drug approval", "novel surgical technique", "gene therapy",
                  "medical device innovation", "cancer immunotherapy"):
        for ev in web_evidence.trials_search(topic, 3):
            items.append({"title": ev.title, "content": f"{ev.title}\n{ev.summary}",
                          "url": ev.url, "source": "trial", "kind": "trial"})

    for rec in openfda.recent_recalls(15):
        product = rec.get("product_description", "")
        if product:
            items.append({"title": f"FDA recall: {product[:100]}",
                          "content": f"Product: {product}\nReason: {rec.get('reason_for_recall', '')}\nDate: {rec.get('report_date', '')}",
                          "url": "https://open.fda.gov/", "source": "openfda", "kind": "openfda"})

    if not items:
        _log_event("evolver", "info", "no new items reachable", auto_repaired=False)
        return {"ingested": 0, "novel": 0, "reachable": False}

    # novelty detection — the threshold adapts to the embedding backend:
    # hashed n-gram vectors carry weak semantics (unrelated texts score low
    # similarity), so a fixed 0.55 cut would flag EVERYTHING as novel on Tier 3.
    novel: list[dict] = []
    if centroid is not None:
        backend = embeddings.status().get("backend", "hashing")
        threshold = 0.55 if backend in ("sentence-transformers", "hf-api") else 0.78
        texts = [i["content"][:1200] for i in items]
        vecs = embeddings.embed(texts)
        for item, v in zip(items, vecs):
            cos = float(v @ centroid)
            item["novelty"] = round(1.0 - cos, 3)
            if item["novelty"] > threshold:
                novel.append(item)
    else:
        novel = items[:8]

    ingested = indexer._ingest_items("self_evolve", "web", [
        {"title": i["title"], "content": i["content"], "url": i["url"],
         "extra_meta": {"live": True, "feed": i["source"], "novelty": i.get("novelty", 0)}}
        for i in items
    ])

    # turn raw novel items into structured patient-facing briefs (cloud tiers)
    _enrich_topics(novel)

    with session_scope() as db:
        seen_urls = {u for (u,) in db.query(EmergingTopic.url).all()}
        for i in novel:
            if i["url"] in seen_urls:
                continue
            db.add(EmergingTopic(title=i["title"][:300], url=i["url"], source=i["source"],
                                 novelty=i.get("novelty", 0.5), summary=i["content"][:500]))
        if novel:
            db.add(HealthEvent(component="evolver", level="info", event="emerging topics detected",
                               detail=f"{len(novel)} novel items, {ingested} chunks ingested",
                               auto_repaired=False, resolved=True))
    logger.info("self-evolve: %d items, %d novel, %d chunks in %.1fs",
                len(items), len(novel), ingested, time.time() - t0)
    scout_result = _scout_blog(novel)
    return {"ingested": ingested, "novel": len(novel), "scanned": len(items),
            "reachable": True, "scout": scout_result}


def _scout_blog(novel: list[dict]) -> dict:
    """Literature scout — writes a weekly digest of structured novel findings
    into the blog (ContentBlock slug blog/scout-<isoweek>) so discoveries
    surface on the site automatically. Cloud tiers only; otherwise skipped."""
    structured = [i for i in novel if i.get("structured")]
    if not structured or not get_settings().scout_blog:
        return {"written": False, "reason": "no structured items or disabled"}
    try:
        import datetime as _dt

        from app.services.content.content_service import upsert_block
        from app.services.providers.router import router
        from app.services.providers.base import CallContext

        if not ((router.gemini.available() and not router.gemini.breaker_open()) or
                (router.hf.available() and not router.hf.breaker_open())):
            return {"written": False, "reason": "cloud unavailable"}

        week = _dt.datetime.now(_dt.timezone.utc).isocalendar()
        slug = f"scout-{week[0]}-w{week[1]:02d}"
        lines = [f"# This week in medicine — scout digest (week {week[1]:02d}, {week[0]})",
                 "",
                 "_Auto-generated by the Auscula literature scout from WHO, CDC, PubMed, "
                 "ClinicalTrials.gov and FDA feeds. Informational only — always confirm with a clinician._",
                 ""]
        for i in structured[:6]:
            lines += [f"## {i['title'][:140]}", "", i["summary"], "", f"[Source]({i['url']})", ""]

        # a short editorial intro synthesizing the week (best-effort)
        try:
            ctx = CallContext(intent="extract", json_mode=False, temperature=0.4, max_tokens=400)
            src = "\n".join(f"- {i['title'][:100]}: {i['summary'][:200]}" for i in structured[:6])
            gen, _ = router.generate(
                "You are a medical editor. Write a 3-4 sentence intro for a weekly digest of these findings. "
                "Plain language, no diagnosis, no hype.",
                [{"role": "user", "content": src[:2400]}], ctx,
            )
            if gen.ok:
                lines.insert(3, gen.text.strip())
                lines.insert(4, "")
        except Exception:
            pass

        with session_scope() as db:
            upsert_block(db, slug=slug, kind="markdown",
                         title=f"Scout digest — week {week[1]:02d}, {week[0]}",
                         body_md="\n".join(lines))
        return {"written": True, "slug": slug}
    except Exception as e:
        logger.debug("scout blog failed: %s", e)
        return {"written": False, "reason": str(e)[:120]}


def _log_event(component: str, level: str, event: str, auto_repaired: bool = False, detail: str = "") -> None:
    with session_scope() as db:
        db.add(HealthEvent(component=component, level=level, event=event, detail=detail,
                           auto_repaired=auto_repaired, resolved=True))


class EvolverThread(BackgroundWorker):
    daemon = True

    def run(self) -> None:
        interval = get_settings().evolve_interval_minutes * 60
        if self.stopping.wait(20):
            return  # let the index settle after boot
        while not self.stopping.is_set():
            try:
                run_evolution()
            except Exception:
                logger.exception("evolver cycle failed")
                _log_event("evolver", "error", "evolution cycle failed")
            self.stopping.wait(max(1, interval))
