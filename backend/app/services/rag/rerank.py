"""Retrieval quality boosters: cross-encoder reranking + BM25 hybrid fusion.

1. CrossEncoder reranker (ms-marco-MiniLM-L6-v2) — rescores the top vector
   candidates jointly with the query. Loaded lazily under the global torch
   inference lock (concurrent transformers use segfaults on macOS); any
   failure falls back to the existing lexical+vector scoring silently.
2. BM25 over the SQLite mirror (doc_key ↔ chroma id) — catches exact terms
   ("HbA1c", "ferritin") that dense embeddings blur. Fused with vector ranks
   by Reciprocal Rank Fusion.
"""
from __future__ import annotations

import math
import re
import threading
import time

from app.core.logging import logger
from app.services.rag.embeddings import TORCH_INFER_LOCK

_reranker_lock = threading.Lock()
_reranker = None
_reranker_failed_at = 0.0
_RETRY_SECS = 600.0

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
_STOP = set(
    "the a an of and or to in for with on is are was were be been by at as from that this it its into "
    "if then than so such not no nor but about over under after before between during without within "
    "also may can could should would might will shall must do does did done has have had".split()
)


# ---------------------------------------------------------------- reranker
def _load_reranker():
    global _reranker, _reranker_failed_at
    now = time.monotonic()
    if _reranker is not None:
        return _reranker
    if _reranker_failed_at and now - _reranker_failed_at < _RETRY_SECS:
        return None
    with _reranker_lock:
        if _reranker is not None:
            return _reranker
        if _reranker_failed_at and time.monotonic() - _reranker_failed_at < _RETRY_SECS:
            return None
        try:
            from sentence_transformers import CrossEncoder

            with TORCH_INFER_LOCK:
                _reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2")
            logger.info("reranker loaded: ms-marco-MiniLM-L6-v2")
        except Exception as e:
            _reranker_failed_at = time.monotonic()
            logger.warning("reranker unavailable (will retry): %s", str(e)[:120])
            return None
    return _reranker


def rerank(query: str, candidates: list[dict], top_k: int = 8) -> list[dict] | None:
    """Rescore candidates (dicts with 'text') against the query. Returns None
    when the model is unavailable so callers keep their current ordering."""
    model = _load_reranker()
    if model is None or not candidates:
        return None
    try:
        pairs = [(query, c["text"][:1200]) for c in candidates]
        with TORCH_INFER_LOCK:
            scores = model.predict(pairs, show_progress_bar=False, batch_size=32)
        order = sorted(range(len(candidates)), key=lambda i: -float(scores[i]))
        out: list[dict] = []
        for rank, i in enumerate(order[:top_k]):
            c = dict(candidates[i])
            # normalize the reranker score into the retrieval blend's range
            c["rerank_score"] = round(float(scores[i]), 4)
            c["rank"] = rank
            out.append(c)
        return out
    except Exception as e:
        logger.debug("rerank failed: %s", e)
        return None


# ------------------------------------------------------------------- bm25
class BM25:
    """Lightweight BM25 over the knowledge mirror. Corpus builds lazily on
    first query and rebuilds when the mirror grows (chunk count changes)."""

    def __init__(self, k1: float = 1.4, b: float = 0.72) -> None:
        self.k1, self.b = k1, b
        self._lock = threading.Lock()
        self._docs: dict[str, dict] = {}  # doc_key -> {tokens, len}
        self._df: dict[str, int] = {}
        self._avg_len = 1.0
        self._built_count = -1

    def _build(self, expected_count: int | None = None) -> None:
        with self._lock:
            try:
                from app.db.database import session_scope
                from app.db.models import KnowledgeChunk

                with session_scope() as db:
                    rows = db.query(
                        KnowledgeChunk.doc_key,
                        KnowledgeChunk.content,
                        KnowledgeChunk.source,
                    ).all()
                docs: dict[str, dict] = {}
                df: dict[str, int] = {}
                total_len = 0
                for doc_key, content, _source in rows:
                    toks = [t for t in _TOKEN_RE.findall(content.lower()) if t not in _STOP]
                    docs[doc_key] = {"toks": toks, "len": max(1, len(toks))}
                    total_len += len(toks)
                    for t in set(toks):
                        df[t] = df.get(t, 0) + 1
                self._docs, self._df = docs, df
                self._avg_len = max(1.0, total_len / max(1, len(docs)))
                self._built_count = expected_count if expected_count is not None else len(docs)
                logger.info("bm25 corpus built: %d docs", len(docs))
            except Exception as e:
                logger.warning("bm25 build failed: %s", e)

    def search(self, query: str, k: int = 8) -> list[tuple[str, float]]:
        try:
            from app.db.models import KnowledgeChunk

            expected = None
            from app.db.database import session_scope

            with session_scope() as db:
                expected = db.query(KnowledgeChunk.doc_key).count()
        except Exception:
            expected = None
        if expected != self._built_count:
            self._build(expected)
            if not self._docs:
                return []
        qtoks = [t for t in _TOKEN_RE.findall(query.lower()) if t not in _STOP]
        if not qtoks:
            return []
        n = len(self._docs)
        scores: dict[str, float] = {}
        for doc_key, doc in self._docs.items():
            tf: dict[str, int] = {}
            for t in doc["toks"]:
                tf[t] = tf.get(t, 0) + 1
            s = 0.0
            for t in qtoks:
                if t not in tf:
                    continue
                idf = math.log(1 + (n - self._df.get(t, 0) + 0.5) / (self._df.get(t, 0) + 0.5))
                denom = tf[t] + self.k1 * (1 - self.b + self.b * doc["len"] / self._avg_len)
                s += idf * (tf[t] * (self.k1 + 1)) / denom
            if s > 0:
                scores[doc_key] = s
        if not scores:
            return []
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])[:k]
        return ranked


bm25 = BM25()
