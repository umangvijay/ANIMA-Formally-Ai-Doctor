"""The Auscula knowledge indexer — run BEFORE serving (LLM-first: index first).

Ingestion sources, in order:
  1. Seed knowledge     — curated clinical reference markdown (backend/seed/knowledge)
  2. MedMCQA            — local question/answer dataset (ai_doctor_data/medmcqa)
  3. DrugBank vocab     — local drug vocabulary CSV (ai_doctor_data/drugbank)
  4. Live web           — WHO Disease Outbreak News + CDC newsroom feeds
  5. Live PubMed        — recent literature for core topic queries
  6. Live OpenFDA       — latest drug enforcement recalls

Everything is idempotent (doc_key = hash of source+content) and every source is
mirrored into the knowledge_chunks table so the self-heal loop can rebuild.
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import threading
import time
from pathlib import Path
from xml.etree import ElementTree

from app.core.config import get_settings, PROJECT_ROOT
from app.core.logging import logger
from app.db.database import session_scope
from app.db.models import KnowledgeChunk, KnowledgeSource
from app.services.providers.openfda import openfda
from app.services.providers.web_evidence import web_evidence
from app.services.rag import store
from app.services.rag.chunker import chunk_qa, chunk_rows, chunk_text
from app.services.rag.index_state import index_state

BATCH = 64


def _doc_key(source: str, content: str) -> str:
    return hashlib.sha1(f"{source}::{content[:400]}".encode()).hexdigest()[:32]


def _hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()[:32]


class Indexer:
    def __init__(self) -> None:
        self._build_lock = threading.Lock()

    # ------------------------------------------------------------------
    def build(self, full: bool = False, background: bool = False) -> dict:
        if background:
            t = threading.Thread(target=self._build_blocking, args=(full,), daemon=True, name="indexer")
            t.start()
            return {"started": True, "mode": "background"}
        return self._build_blocking(full)

    def _build_blocking(self, full: bool = False) -> dict:
        with self._build_lock:
            try:
                return self._build_inner(full)
            except Exception as e:
                logger.exception("index build failed")
                index_state.finish(ok=False, error=str(e)[:300])
                return {"status": "degraded", "error": str(e)[:300]}

    def _build_inner(self, full: bool) -> dict:
        # If the vector collection is empty but the mirror still holds chunks
        # (e.g. the embedding backend switched, changing the collection name),
        # the mirror dedupe below would skip everything and leave the index
        # empty — clear the mirror so every chunk re-embeds into the new space.
        try:
            if store.count() == 0:
                with session_scope() as db:
                    n = db.query(KnowledgeChunk).delete()
                if n:
                    logger.info("vector store empty — cleared %d mirror chunks for full re-embed", n)
        except Exception:
            logger.exception("mirror reset check failed")

        index_state.start(sources_total=6)
        sources = [
            ("seed_knowledge", self._ingest_seed),
            ("medmcqa", lambda: self._ingest_medmcqa(full)),
            ("drugbank", self._ingest_drugbank),
            ("who_cdc_feeds", self._ingest_feeds),
            ("pubmed_recent", self._ingest_pubmed),
            ("openfda_recalls", self._ingest_recalls),
        ]
        done = 0
        for name, fn in sources:
            index_state.phase(f"indexing {name}", source=name)
            status = "ok"
            detail = ""
            try:
                n = fn()
                detail = f"{n} chunks"
                index_state.progress(chunks=n, sources_done=done + 1)
            except Exception as e:
                logger.exception("source %s failed", name)
                status = "failed"
                detail = str(e)[:200]
            with session_scope() as db:
                self._record_source(db, name, status, detail)
            done += 1
        total = store.count()
        index_state.finish(ok=total > 0)
        return {"status": "ready" if total else "empty", "chunks": total}

    @staticmethod
    def _record_source(db, name: str, status: str, detail: str) -> None:
        from datetime import datetime, timezone

        existing = db.query(KnowledgeSource).filter(KnowledgeSource.name == name).first()
        if existing:
            existing.status = status
            existing.detail = detail
            existing.ingested_at = datetime.now(timezone.utc)
            existing.chunk_count = db.query(KnowledgeChunk).filter(KnowledgeChunk.source == name).count()
        else:
            db.add(
                KnowledgeSource(
                    name=name, kind="index", status=status, detail=detail,
                    chunk_count=db.query(KnowledgeChunk).filter(KnowledgeChunk.source == name).count(),
                    ingested_at=datetime.now(timezone.utc),
                )
            )

    # ------------------------------------------------------------------
    def _ingest_items(self, source: str, kind: str, items: list[dict]) -> int:
        """items: {title, content, url, extra_meta}. Dedupe by content hash; upsert to store + mirror."""
        stored = 0
        buffer: list[dict] = []
        seen_in_batch: set[str] = set()
        with session_scope() as db:
            for item in items:
                content = (item.get("content") or "").strip()
                if len(content) < 40:
                    continue
                key = _doc_key(source, content)
                h = _hash(content)
                if key in seen_in_batch:
                    continue
                exists = db.query(KnowledgeChunk.id).filter(KnowledgeChunk.doc_key == key).first()
                if exists:
                    continue
                seen_in_batch.add(key)
                db.add(
                    KnowledgeChunk(
                        doc_key=key,
                        source=source,
                        kind=kind,
                        title=item.get("title", "")[:300],
                        url=item.get("url", "")[:500],
                        chunk_index=0,
                        content=content,
                        content_hash=h,
                    )
                )
                buffer.append(
                    {
                        "id": key,
                        "text": content,
                        "metadata": {
                            "source": source,
                            "kind": kind,
                            "title": item.get("title", "")[:200],
                            "url": item.get("url", ""),
                            "ingested_at": time.time(),
                            **(item.get("extra_meta") or {}),
                        },
                    }
                )
                if len(buffer) >= BATCH:
                    store.upsert_chunks(buffer)
                    stored += len(buffer)
                    index_state.progress(chunks=len(buffer))
                    buffer = []
        if buffer:
            store.upsert_chunks(buffer)
            stored += len(buffer)
        return stored

    # ---- sources ------------------------------------------------------
    def _ingest_seed(self) -> int:
        seed_dir = Path(__file__).resolve().parents[3] / "seed" / "knowledge"
        items = []
        if seed_dir.exists():
            for md in sorted(seed_dir.glob("*.md")):
                text = md.read_text(encoding="utf-8")
                base_title = md.stem.replace("_", " ").title()
                for ch in chunk_text(text, title=base_title):
                    items.append(
                        {
                            "title": f"{base_title}" + (f" — {ch.section}" if ch.section else ""),
                            "content": ch.text,
                            "url": "",
                            "extra_meta": {"seed": True, "section": ch.section},
                        }
                    )
        return self._ingest_items("seed_knowledge", "knowledge", items)

    def _ingest_medmcqa(self, full: bool) -> int:
        root = PROJECT_ROOT / "ai_doctor_data" / "medmcqa"
        if not root.exists():
            return 0
        cap = 6000 if full else 2500
        items: list[dict] = []
        files = [root / "dev.json", root / "test.json"]
        train = root / "train.json"
        if train.exists():
            files.append(train)
        loaded = 0
        for path in files:
            if loaded >= cap:
                break
            try:
                raw = path.read_text(encoding="utf-8")
                # files may be a JSON array or JSONL (newline-delimited)
                if raw.lstrip().startswith("["):
                    rows = json.loads(raw)
                else:
                    rows = []
                    for line in raw.splitlines():
                        line = line.strip()
                        if line:
                            try:
                                rows.append(json.loads(line))
                            except json.JSONDecodeError:
                                continue
                if isinstance(rows, dict):
                    rows = rows.get("data", [])
                if path.name == "train.json":
                    random.Random(42).shuffle(rows)
                for row in rows[: max(0, cap - loaded)]:
                    q = (row.get("question") or "").strip()
                    opts = {k: row.get(k) for k in ("opa", "opb", "opc", "opd") if row.get(k)}
                    correct = row.get("cop") or row.get("answer") or ""
                    correct_text = opts.get(str(correct)) if str(correct) in opts else correct
                    explanation = (row.get("explanation") or "").strip()
                    subject = row.get("subject_name") or row.get("subject") or ""
                    if not q:
                        continue
                    answer_text = str(correct_text or "")
                    if opts:
                        answer_text += "  | Options: " + "; ".join(f"{v}" for v in opts.values())
                    if explanation:
                        answer_text += f"  | Explanation: {explanation[:600]}"
                    for ch in chunk_qa(q, answer_text, f"MedMCQA — {subject}"):
                        items.append({"title": f"MedMCQA: {subject}", "content": ch.text, "url": "", "extra_meta": {"dataset": "medmcqa"}})
                    loaded += 1
            except Exception as e:
                logger.warning("medmcqa file %s failed: %s", path.name, e)
        return self._ingest_items("medmcqa", "dataset", items)

    def _ingest_drugbank(self) -> int:
        path = PROJECT_ROOT / "ai_doctor_data" / "drugbank" / "drugbank_vocabulary.csv"
        if not path.exists():
            return 0
        rows: list[str] = []
        with path.open(newline="", encoding="utf-8", errors="replace") as f:
            reader = csv.reader(f)
            for i, row in enumerate(reader):
                if i == 0 or not row:
                    continue
                # DrugBank vocabulary: DrugBank ID, common name, synonyms...
                name = row[1] if len(row) > 1 else row[0]
                synonyms = row[4][:220] if len(row) > 4 and row[4] else ""
                rows.append(f"Drug: {name}" + (f" | Also known as: {synonyms}" if synonyms else ""))
        chunks = chunk_rows(rows, "DrugBank vocabulary")
        items = [
            {"title": "DrugBank drug vocabulary", "content": c.text, "url": "", "extra_meta": {"dataset": "drugbank"}}
            for c in chunks
        ]
        return self._ingest_items("drugbank", "dataset", items)

    def _ingest_feeds(self) -> int:
        items = []
        for ev in web_evidence.who_outbreaks(30) + web_evidence.cdc_news(30):
            items.append(
                {
                    "title": ev.title,
                    "content": f"{ev.title}\n\n{ev.summary}\n\nPublished: {ev.published}\nSource: {ev.source.upper()}",
                    "url": ev.url,
                    "extra_meta": {"feed": ev.source, "live": True},
                }
            )
        return self._ingest_items("who_cdc_feeds", "web", items)

    def _ingest_pubmed(self) -> int:
        topics = [
            "influenza H5N1", "dengue outbreak", "measles resurgence", " Mpox clade",
            "sepsis guidelines", "diabetes management", "hypertension guideline",
            "long covid treatment", "antimicrobial resistance", "vaccination coverage",
        ]
        items = []
        for topic in topics:
            for ev in web_evidence.pubmed_search(topic.strip(), 3):
                items.append(
                    {
                        "title": ev.title,
                        "content": f"{ev.title}\nAuthors: {ev.summary}\nPublished: {ev.published}\nTopic: {topic}",
                        "url": ev.url,
                        "extra_meta": {"topic": topic, "live": True},
                    }
                )
        return self._ingest_items("pubmed_recent", "web", items)

    def _ingest_recalls(self) -> int:
        items = []
        for rec in openfda.recent_recalls(20):
            desc = rec.get("reason_for_recall", "")
            product = rec.get("product_description", "")
            date = rec.get("report_date", "")
            if not product:
                continue
            items.append(
                {
                    "title": f"FDA recall: {product[:120]}",
                    "content": f"FDA drug enforcement report.\nProduct: {product}\nReason: {desc}\nStatus: {rec.get('status', '')}\nReport date: {date}\nClassification: {rec.get('classification', '')}",
                    "url": "https://open.fda.gov/data/enforcement/",
                    "extra_meta": {"live": True, "recall_date": date},
                }
            )
        return self._ingest_items("openfda_recalls", "openfda", items)

    # ------------------------------------------------------------------
    def ingest_user_report(self, user_id: str, report_id: str, text: str, title: str) -> int:
        """Index an uploaded report so follow-up chat can retrieve from it."""
        items = []
        for ch in chunk_text(text, title=title):
            items.append(
                {
                    "title": title,
                    "content": ch.text,
                    "url": "",
                    "extra_meta": {"user_id": user_id, "report_id": report_id, "report": True},
                }
            )
        stored = self._ingest_items(f"report_{report_id}", "report", items)
        with session_scope() as db:
            src = KnowledgeSource(name=f"report_{report_id}", kind="report", status="ok", detail=f"{stored} chunks")
            src.ingested_at = None
            db.add(src)
        return stored


indexer = Indexer()
