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
import threading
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
    for rec in openfda.recent_recalls(15):
        product = rec.get("product_description", "")
        if product:
            items.append({"title": f"FDA recall: {product[:100]}",
                          "content": f"Product: {product}\nReason: {rec.get('reason_for_recall', '')}\nDate: {rec.get('report_date', '')}",
                          "url": "https://open.fda.gov/", "source": "openfda", "kind": "openfda"})

    if not items:
        _log_event("evolver", "info", "no new items reachable", auto_repaired=False)
        return {"ingested": 0, "novel": 0, "reachable": False}

    # novelty detection
    novel: list[dict] = []
    if centroid is not None:
        texts = [i["content"][:1200] for i in items]
        vecs = embeddings.embed(texts)
        for item, v in zip(items, vecs):
            cos = float(v @ centroid)
            item["novelty"] = round(1.0 - cos, 3)
            if item["novelty"] > 0.55:
                novel.append(item)
    else:
        novel = items[:8]

    ingested = indexer._ingest_items("self_evolve", "web", [
        {"title": i["title"], "content": i["content"], "url": i["url"],
         "extra_meta": {"live": True, "feed": i["source"], "novelty": i.get("novelty", 0)}}
        for i in items
    ])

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
    return {"ingested": ingested, "novel": len(novel), "scanned": len(items), "reachable": True}


def _log_event(component: str, level: str, event: str, auto_repaired: bool = False, detail: str = "") -> None:
    with session_scope() as db:
        db.add(HealthEvent(component=component, level=level, event=event, detail=detail,
                           auto_repaired=auto_repaired, resolved=True))


class EvolverThread(threading.Thread):
    daemon = True

    def run(self) -> None:
        interval = get_settings().evolve_interval_minutes * 60
        time.sleep(20)  # let the index settle after boot
        while True:
            try:
                run_evolution()
            except Exception:
                logger.exception("evolver cycle failed")
                _log_event("evolver", "error", "evolution cycle failed")
            time.sleep(interval)
