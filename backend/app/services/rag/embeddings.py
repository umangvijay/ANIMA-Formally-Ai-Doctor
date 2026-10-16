"""Embeddings with a 3-level backend chain.

1. sentence-transformers (local, best)
2. HuggingFace Inference API feature-extraction (uses the HF token)
3. Pure-python hashed n-gram embedding (zero deps, deterministic)

The active backend name is part of the collection namespace: switching backends
invalidates the index so nothing silently mixes vector spaces.
"""
from __future__ import annotations

import hashlib
import math
import re
import threading
import time

import numpy as np

from app.core.config import get_settings
from app.core.logging import logger

_DIM = 384

# One process-wide lock for ALL torch/transformers inference (embeddings AND
# the local generation model) — concurrent forward passes segfault on macOS.
TORCH_INFER_LOCK = threading.Lock()


class EmbeddingBackend:
    # re-attempt sentence-transformers at most every 10 min after a failure
    # (first load can fail transiently — model downloading, slow disk, OOM)
    _RETRY_INTERVAL = 600.0

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._infer_lock = threading.Lock()  # transformers/torch encode is NOT thread-safe
        self._model = None
        self._tried = False
        self._last_fail = 0.0
        self.active_backend = "hashing"
        self.model_name = "hashed-ngram-384"

    # ------------------------------------------------------------------
    def _try_sentence_transformers(self) -> bool:
        now = time.monotonic()
        if self._tried and (self._model is not None or now - self._last_fail < self._RETRY_INTERVAL):
            return self._model is not None
        with self._lock:
            now = time.monotonic()
            if self._tried and (self._model is not None or now - self._last_fail < self._RETRY_INTERVAL):
                return self._model is not None
            self._tried = True
            try:
                from sentence_transformers import SentenceTransformer

                name = get_settings().hf_embedding_model
                self._model = SentenceTransformer(name)
                self.active_backend = "sentence-transformers"
                self.model_name = name
                logger.info("embeddings: sentence-transformers loaded (%s)", name)
                return True
            except Exception as e:
                self._last_fail = time.monotonic()
                logger.warning("sentence-transformers unavailable (will retry): %s", str(e)[:150])
                self._model = None
        return False

    def _hf_api_embed(self, texts: list[str]) -> np.ndarray | None:
        s = get_settings()
        if not s.hf_token:
            return None
        try:
            import httpx

            resp = httpx.post(
                f"https://router.huggingface.co/hf-inference/models/{s.hf_embedding_model}/pipeline/feature-extraction",
                headers={"Authorization": f"Bearer {s.hf_token}"},
                json={"inputs": texts[:32], "options": {"wait_for_model": True}},
                timeout=60.0,
            )
            if resp.status_code == 200:
                arr = np.array(resp.json(), dtype=float)
                if arr.ndim == 3:  # (batch, seq, dim) -> mean pool
                    arr = arr.mean(axis=1)
                self.active_backend = "hf-api"
                self.model_name = s.hf_embedding_model
                return self._normalize(arr)
        except Exception as e:
            logger.debug("hf-api embeddings failed: %s", e)
        return None

    # ------------------------------------------------------------------
    @staticmethod
    def _hashing_embed(texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), _DIM), dtype=float)
        for i, text in enumerate(texts):
            grams = re.findall(r"[a-z0-9]{2,}", text.lower())
            grams += [f"{grams[j]}_{grams[j+1]}" for j in range(len(grams) - 1)]
            for g in grams:
                h = int.from_bytes(hashlib.md5(g.encode()).digest()[:4], "little")
                idx = h % _DIM
                sign = 1.0 if (h >> 31) & 1 == 0 else -1.0
                out[i, idx] += sign
        return EmbeddingBackend._normalize(out)

    @staticmethod
    def _normalize(arr: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return arr / norms

    # ------------------------------------------------------------------
    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, _DIM), dtype=float)
        # Serialize ALL backend work: model load + forward passes. Two threads
        # inside transformers' mask utilities at once segfaults the process
        # (request retrieval vs the self-evolve loop embedding feeds).
        with TORCH_INFER_LOCK:
            if self._try_sentence_transformers():
                vecs = self._model.encode(texts, show_progress_bar=False, batch_size=64)
                arr = np.array(vecs, dtype=float)
                if arr.ndim == 1:
                    arr = arr.reshape(1, -1)
                return self._normalize(arr)
            api = self._hf_api_embed(texts)
            if api is not None and api.shape[0] == len(texts):
                return api
            self.active_backend = "hashing"
            return self._hashing_embed(texts)

    def embed_one(self, text: str) -> np.ndarray:
        return self.embed([text])[0]

    def status(self) -> dict:
        return {
            "backend": self.active_backend,
            "model": self.model_name,
            "dimension": _DIM,
        }


embeddings = EmbeddingBackend()
