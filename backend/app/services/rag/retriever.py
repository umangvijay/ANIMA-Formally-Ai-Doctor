"""Retrieval: vector search + lexical rerank + context packing with citations."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.services.rag import store


# Tunable retrieval parameters — the auto-tuner writes these from SettingKV
# ("retrieval_params"); None values fall back to the in-code defaults.
TUNED: dict = {"mmr_lambda": None, "knowledge_boost": None, "dataset_floor": None}


@dataclass
class Evidence:
    text: str
    source: str
    kind: str
    title: str = ""
    url: str = ""
    score: float = 0.0

    def as_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source,
            "kind": self.kind,
            "published": "",
            "summary": self.text[:400],
            "score": self.score,
        }


@dataclass
class RetrievalResult:
    evidence: list[Evidence] = field(default_factory=list)
    context_text: str = ""
    total_tokens_approx: int = 0


_STOP = set("the a an of and or to in for with on is are was were be been by at as from that this it its into if then than so such not no nor but about over under after before between during without within also may can could should would might will shall must do does did done has have had".split())


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{2,}", text.lower()) if t not in _STOP}


def _stem(t: str) -> str:
    for suf in ("ingly", "edly", "ing", "ies", "ied", "ers", "er", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            base = t[: -len(suf)]
            if suf in ("ies", "ied"):
                base += "y"
            return base
    return t


def _lexical_overlap(qtok: set[str], ttok: set[str]) -> float:
    """Stemmed overlap so painful/pain, cramps/cramp, swollen/swelling align."""
    t_stems = {_stem(t) for t in ttok}
    hit = 0
    for q in qtok:
        qs = _stem(q)
        if q in ttok or qs in t_stems:
            hit += 1
            continue
        if len(qs) >= 4 and any(qs in t for t in ttok):
            hit += 1
    return hit / max(1, len(qtok))


def retrieve(query: str, k: int = 10, user_id: str | None = None,
             kinds: list[str] | None = None) -> RetrievalResult:
    """Vector retrieve, hybrid-fuse with BM25, cross-encoder rerank, then
    MMR-select; optionally include the user's own indexed reports."""
    candidates = store.query(query, k=k + 16)
    if user_id:
        personal = store.query(query, k=4, where={"user_id": user_id})
        candidates.extend(personal)

    # ---- hybrid fusion: BM25 over the mirror (RRF by doc_key) ------------
    rrf: dict[str, float] = {}
    try:
        from app.services.rag.rerank import bm25

        for rank, (doc_key, _s) in enumerate(bm25.search(query, k=k + 10)):
            rrf[doc_key] = rrf.get(doc_key, 0.0) + 1.0 / (60.0 + rank)
    except Exception:
        pass

    qtok = _tokens(query)
    scored: list[Evidence] = []
    dataset_kept = 0
    for c in candidates:
        meta = c.get("metadata") or {}
        if kinds and meta.get("kind") not in kinds:
            continue
        text = c.get("text", "")
        ttok = _tokens(text)
        overlap = _lexical_overlap(qtok, ttok)
        # cosine distance (chroma) → similarity; blend with lexical overlap
        sim = 1.0 - float(c.get("distance", 1.0))
        # curated knowledge serves patients best; exam datasets are supporting material
        kb = TUNED.get("knowledge_boost") or {"knowledge": 0.14, "web": 0.07, "report": 0.05, "openfda": 0.08, "dataset": 0.0}
        kind_boost = kb.get(meta.get("kind", ""), 0.0)
        # reciprocal-rank-fusion boost from the BM25 channel (≈0..0.05)
        rrf_boost = rrf.get(c.get("id", ""), 0.0) * 0.9
        score = 0.6 * sim + 0.3 * overlap + kind_boost + rrf_boost
        # relevance floor: exam-question chunks (MedMCQA trivia) must show real
        # lexical overlap with the query to enter a patient answer at all — and
        # even then only a couple, so curated guidance always leads.
        if meta.get("kind") == "dataset":
            if overlap < (TUNED.get("dataset_floor") or 0.18) or dataset_kept >= 2:
                continue
            dataset_kept += 1
        scored.append(
            Evidence(
                text=text,
                source=meta.get("source", "knowledge"),
                kind=meta.get("kind", "knowledge"),
                title=meta.get("title", ""),
                url=meta.get("url", ""),
                score=round(score, 3),
            )
        )
    scored.sort(key=lambda e: -e.score)

    # ---- cross-encoder rerank of the top slice ---------------------------
    shortlist = scored[:18]
    try:
        from app.services.rag.rerank import rerank as _rerank

        rr = _rerank(
            query,
            [{"id": i, "text": e.text} for i, e in enumerate(shortlist)],
            top_k=len(shortlist),
        )
        if rr:
            order = {d["id"]: d["rerank_score"] for d in rr}
            # fold the reranker's judgment into the blend (score ≈ -6..8 raw)
            for i, ev in enumerate(shortlist):
                raw = order.get(i)
                if raw is not None:
                    ev.score = round(ev.score + 0.045 * raw, 3)
            shortlist.sort(key=lambda e: -e.score)
    except Exception:
        pass

    # MMR-style selection: relevance minus redundancy — diverse, non-duplicate evidence
    kept: list[Evidence] = []
    seen_tokens: list[set[str]] = []
    _LAMBDA = TUNED.get("mmr_lambda") or 0.82  # relevance vs diversity balance
    for ev in shortlist:
        t = _tokens(ev.text)
        max_sim = max((len(t & s) / max(1, len(t) | len(s))) for s in seen_tokens) if seen_tokens else 0.0
        mmr = _LAMBDA * ev.score - (1 - _LAMBDA) * max_sim * ev.score
        if max_sim > 0.72:  # near-duplicate hard skip
            continue
        if kept and mmr <= 0:
            continue
        seen_tokens.append(t)
        kept.append(ev)
        if len(kept) >= k:
            break

    # pack context with citation markers, compressing oversized chunks to their
    # most query-relevant sentences (keeps the LLM prompt focused, not padded)
    blocks = []
    total = 0
    for i, ev in enumerate(kept, 1):
        text = ev.text if len(ev.text) <= 900 else _compress(ev.text, query)
        block = f"[{i}] ({ev.kind}:{ev.source}) {text}"
        blocks.append(block)
        total += len(block)
        if total > 14000:
            break
    return RetrievalResult(evidence=kept, context_text="\n\n".join(blocks), total_tokens_approx=total // 4)


def _compress(text: str, query: str, max_chars: int = 850) -> str:
    """Keep the most query-relevant sentences of a long chunk (cheap extractive
    compression — the LLM gets signal, not padding)."""
    qtok = _tokens(query)
    best: list[tuple[float, int, str]] = []
    for idx, sent in enumerate(re.split(r"(?<=[.!?])\s+", text)):
        if len(sent) < 30:
            continue
        stok = _tokens(sent)
        overlap = len(qtok & stok) / max(1, len(stok) ** 0.5)
        best.append((overlap, -idx, sent))
    best.sort(reverse=True)
    kept, size = [], 0
    for _, _, sent in best:
        kept.append(sent)
        size += len(sent)
        if size >= max_chars:
            break
    kept.sort(key=lambda s: text.find(s[:30]))
    return " ".join(kept)
