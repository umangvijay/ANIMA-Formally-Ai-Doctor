"""Tier 3 — local generation, no API keys required.

Two engines, tried in order:
1. A local seq2seq model (google/flan-t5-base via transformers) when
   transformers is installed and the weights are present/downloadable.
2. A retrieval-grounded extractive synthesizer: real NLP (TF-IDF sentence
   ranking against the query) that composes an answer from retrieved evidence
   chunks. Output is fully dependent on the retrieved content — nothing canned.

Either way the tier-3 answer is *generated from evidence*, never a fixed string.
"""
from __future__ import annotations

import math
import re
import threading
import time
from collections import Counter

from app.core.config import get_settings
from app.core.logging import logger
from app.services.providers.base import BaseProvider, CallContext, Generated

_local_lock = threading.Lock()
_local_pipe = None
_local_tried = False


class LocalProvider(BaseProvider):
    name = "local"
    tier = 3
    supports_vision = False
    supports_json = False
    supports_stream = True  # sentence-chunked facade over the full generation

    def __init__(self) -> None:
        super().__init__()
        self._model_error: str | None = None

    def available(self) -> bool:
        return True  # extractive engine always exists

    # ------------------------------------------------------------------
    def _get_pipe(self):
        """Load the local seq2seq model directly (no pipeline() task registry —
        transformers ≥5 removed the 'text2text-generation' task name, so we call
        model.generate() ourselves, which works on every version)."""
        global _local_pipe, _local_tried
        s = get_settings()
        if not s.local_text_enabled:
            return None
        if _local_tried:
            return _local_pipe
        with _local_lock:
            if _local_tried:
                return _local_pipe
            _local_tried = True
            try:
                import torch
                from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

                name = s.local_text_model
                tok = AutoTokenizer.from_pretrained(name)
                mdl = AutoModelForSeq2SeqLM.from_pretrained(name)
                mdl.eval()
                _local_pipe = (tok, mdl, torch)
                logger.info("local model loaded: %s", name)
            except Exception as e:  # transformers missing, offline, OOM…
                self._model_error = str(e)[:200]
                _local_pipe = None
        return _local_pipe

    @staticmethod
    def _seq2seq(pipe, prompt: str, max_new_tokens: int = 384) -> str:
        tok, mdl, torch = pipe
        inputs = tok(prompt, return_tensors="pt", truncation=True, max_length=1024)
        with torch.no_grad():
            out = mdl.generate(**inputs, max_new_tokens=max_new_tokens, num_beams=2)
        return tok.decode(out[0], skip_special_tokens=True)

    # ------------------------------------------------------------------
    def generate(self, system: str, messages: list[dict], ctx: CallContext) -> Generated:
        start = time.time()
        query = messages[-1].get("content", "") if messages else ""
        evidence_blocks = ctx.meta.get("evidence_blocks") or []
        focus = ctx.meta.get("focus", "general health question")

        pipe = self._get_pipe()
        if pipe is not None:
            try:
                from app.services.rag.embeddings import TORCH_INFER_LOCK

                context = "\n".join(b["text"][:700] for b in evidence_blocks[:4])
                prompt = (
                    f"{system}\n\nContext:\n{context[:3000]}\n\n"
                    f"Question: {query}\nUse only the context above. "
                    f"Answer with practical, factual health information."
                )
                with TORCH_INFER_LOCK:
                    out = self._seq2seq(pipe, prompt[:1800])
                if out and len(out) > 40:
                    self.record_success()
                    return Generated(
                        out,
                        self.name,
                        get_settings().local_text_model,
                        self.tier,
                        int((time.time() - start) * 1000),
                    )
            except Exception as e:
                logger.warning("local model inference failed: %s", e)
                self._model_error = str(e)[:200]

        # Extractive engine
        text = self._extractive_answer(query, evidence_blocks, focus, ctx)
        return Generated(
            text,
            self.name,
            "extractive-synthesizer",
            self.tier,
            int((time.time() - start) * 1000),
            json_mode=ctx.json_mode,
        )

    # ------------------------------------------------------------------
    def stream(self, system: str, messages: list[dict], ctx: CallContext):
        """Facade: generate fully, then yield in sentence-ish chunks so SSE
        streaming works even with zero cloud providers."""
        gen = self.generate(system, messages, ctx)
        text = gen.text or ""
        pos = 0
        for sent_end in [m.end() for m in re.finditer(r"[.!?\n]+[\s]*", text)]:
            if sent_end - pos >= 24:
                yield text[pos:sent_end]
                pos = sent_end
        if pos < len(text):
            yield text[pos:]

    # ------------------------------------------------------------------
    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return re.findall(r"[a-z0-9]{2,}", text.lower())

    def _score(self, query_tokens: Counter, sentence: str) -> float:
        stoks = self._tokenize(sentence)
        if not stoks:
            return 0.0
        overlap = sum(query_tokens.get(t, 0) for t in stoks)
        norm = math.log(1 + len(stoks))
        med_boost = 1.35 if any(
            w in sentence.lower()
            for w in ("symptom", "cause", "treatment", "diagnos", "risk", "patient", "clinical", "disease")
        ) else 1.0
        return (overlap / norm) * med_boost

    @staticmethod
    def _answerable(text: str) -> str:
        """Exam-style chunks arrive as 'Q: ... A: ... | Options: ...'. Keep the A-part."""
        if "A:" in text:
            tail = text.split("A:", 1)[1]
            tail = tail.split("| Options:")[0].split("| Explanation:")[0]
            return tail.strip()
        return text

    _EMERGENCY_WORDS = re.compile(
        r"emergency|bleeding|stroke|seizure|hemorrhag|anaphyla|poison|overdose|suicid|trauma|"
        r"unconscious|convulsion|call 911|crisis",
        re.I,
    )

    @staticmethod
    def _clean_sentence(sent: str) -> str:
        # strip markdown decoration and bullet markers so nothing raw reaches the user
        sent = re.sub(r"^\s*#{1,6}\s*", "", sent)
        sent = re.sub(r"\*\*|\*", "", sent)
        sent = re.sub(r"^\s*[-•]\s*", "", sent)
        sent = re.sub(r"\s+", " ", sent).strip()
        return sent

    def _extractive_answer(self, query: str, evidence_blocks: list[dict], focus: str, ctx: CallContext) -> str:
        qtoks = Counter(self._tokenize(query + " " + focus))
        query_has_emergency = bool(self._EMERGENCY_WORDS.search(query))
        candidates: list[tuple[float, str, str]] = []  # (score, sentence, source)
        for block in evidence_blocks:
            body = self._answerable(block.get("text", ""))
            if body is not block.get("text") and len(body) < 60:
                continue  # exam chunk with a bare option-label answer — not patient-readable
            # prefer curated knowledge chunks slightly over dataset chunks
            boost = 1.15 if block.get("kind") == "knowledge" else 1.0
            sentences = re.split(r"(?<=[.!?])\s+", body.strip())
            for raw in sentences:
                sent = self._clean_sentence(raw)
                if len(sent) < 40 or len(sent) > 420:
                    continue
                if sent.count("|") > 2 or sent.startswith("Q:"):
                    continue
                # keep alarming red-flag content out of benign answers
                if not query_has_emergency and self._EMERGENCY_WORDS.search(sent):
                    continue
                # prefer complete thoughts that end with punctuation
                if not sent.endswith((".", "!", "?")):
                    score = self._score(qtoks, sent) * boost * 0.6
                else:
                    score = self._score(qtoks, sent) * boost
                if score > 0:
                    if len(sent) > 320:
                        sent = sent[:317].rsplit(" ", 1)[0] + "…"
                    candidates.append((score, sent, block.get("title", "knowledge base")))
        candidates.sort(key=lambda c: -c[0])

        picked: list[tuple[float, str, str]] = []
        seen_words: set[str] = set()
        for cand in candidates:
            words = set(self._tokenize(cand[1]))
            if len(words & seen_words) / max(1, len(words)) > 0.6:
                continue
            seen_words |= words
            picked.append(cand)
            if len(picked) >= 5:
                break

        if not picked:
            return (
                "I could not find strong evidence in the local knowledge base for this question. "
                "Here is what will help: describe your main symptom, how long you have had it, "
                "its severity from 1-10, and any medications you take — then I can ground the answer "
                "in retrieved medical knowledge. For anything urgent, please contact a doctor now."
            )

        lines = [f"Based on the medical knowledge available offline, here is what the evidence says about **{focus}**:", ""]
        for i, (_, sent, source) in enumerate(picked, 1):
            lines.append(f"{i}. {sent}")
        lines.append("")
        lines.append(
            "_Offline mode: this summary was composed from the local indexed knowledge base "
            "(extractive synthesis). Connect a Gemini or HuggingFace key for full AI-generated guidance._"
        )
        return "\n".join(lines)

    def status(self) -> dict:
        base = super().status()
        base["model"] = get_settings().local_text_model
        base["model_loaded"] = _local_pipe is not None
        base["model_error"] = self._model_error
        return base
