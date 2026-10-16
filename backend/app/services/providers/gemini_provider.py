"""Tier 1 — Google Gemini via REST with a multi-key pool.

Any number of keys (GEMINI_API_KEY / GEMINI_API_KEYS=k1,k2,…). When a key hits
a quota or rate limit the pool benches it and the SAME request transparently
continues on the next healthy key, then the next model — the user never sees
a 429. 429 → key benched 1h; 401/403 → benched for the day; 404 → next model.
"""
from __future__ import annotations

import base64
import time

import httpx

from app.core.config import get_settings
from app.core.logging import logger
from app.services.providers.base import BaseProvider, CallContext, Generated, ProviderError
from app.services.providers.keypool import KeyPool, mask

_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider(BaseProvider):
    name = "gemini"
    tier = 1
    supports_vision = True
    supports_json = True
    supports_stream = True

    def __init__(self) -> None:
        super().__init__()
        self._client = httpx.Client(timeout=90.0)
        self._pool = KeyPool(get_settings().gemini_key_list, "gemini")

    def available(self) -> bool:
        return len(self._pool) > 0

    # ------------------------------------------------------------------
    def _payload(self, system: str, contents: list[dict], ctx: CallContext, json_mode: bool) -> dict:
        payload: dict = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {
                "temperature": ctx.temperature,
                "maxOutputTokens": ctx.max_tokens,
            },
        }
        if json_mode:
            payload["generationConfig"]["responseMimeType"] = "application/json"
        return payload

    @staticmethod
    def _to_contents(messages: list[dict]) -> list[dict]:
        out = []
        for m in messages:
            role = "model" if m.get("role") == "assistant" else "user"
            out.append({"role": role, "parts": [{"text": m.get("content", "")}]})
        return out

    def generate(self, system: str, messages: list[dict], ctx: CallContext) -> Generated:
        return self._call(self._to_contents(messages), system, ctx)

    def generate_vision(self, system: str, prompt: str, image_b64: str, mime: str, ctx: CallContext) -> Generated:
        contents = [{"role": "user", "parts": [
            {"text": prompt},
            {"inline_data": {"mime_type": mime, "data": image_b64}},
        ]}]
        return self._call(contents, system, ctx)

    def _call(self, contents: list[dict], system: str, ctx: CallContext) -> Generated:
        keys = self._pool.candidates()
        if not keys:
            return Generated("", self.name, "", self.tier, 0, error="all_api_keys_benched")
        start = time.time()
        last_err = "no_model"
        tried = 0
        for model in get_settings().gemini_model_list:
            for key in keys:
                tried += 1
                try:
                    resp = self._client.post(
                        f"{_BASE}/{model}:generateContent",
                        headers={"x-goog-api-key": key},
                        json=self._payload(system, contents, ctx, ctx.json_mode),
                    )
                    latency = int((time.time() - start) * 1000)
                    if resp.status_code == 200:
                        data = resp.json()
                        text = self._extract_text(data)
                        if text is None:
                            block = self._block_reason(data)
                            self._pool.mark_fail(key, None, block or "empty")
                            last_err = block or "empty_response"
                            continue
                        self._pool.mark_ok(key)
                        gen = Generated(text, self.name, model, self.tier, latency, json_mode=ctx.json_mode)
                        gen.extra = {"key": mask(key), "attempts": tried}  # type: ignore[attr-defined]
                        return gen
                    if resp.status_code in (429, 401, 403):
                        # auto-detect exhausted/bad key — bench it, transparently try the next
                        self._pool.mark_fail(key, resp.status_code, resp.text[:120])
                        last_err = f"key {mask(key)} HTTP {resp.status_code}"
                        continue
                    if resp.status_code == 404:
                        last_err = f"model {model} not found"
                        break  # next model
                    last_err = f"HTTP {resp.status_code}: {resp.text[:150]}"
                except httpx.HTTPError as e:
                    last_err = f"network: {e}"
        return Generated("", self.name, "", self.tier, int((time.time() - start) * 1000), error=last_err)

    def stream(self, system: str, messages: list[dict], ctx: CallContext):
        s = get_settings()
        keys = self._pool.candidates()
        if not keys:
            raise ProviderError("all_api_keys_benched")
        payload = self._payload(system, self._to_contents(messages), ctx, False)
        last_err = "no_model"
        for model in s.gemini_model_list:
            for key in keys:
                try:
                    with self._client.stream(
                        "POST",
                        f"{_BASE}/{model}:streamGenerateContent",
                        params={"alt": "sse"},
                        headers={"x-goog-api-key": key},
                        json=payload,
                    ) as resp:
                        if resp.status_code == 404:
                            last_err = f"model {model} not found"
                            break
                        if resp.status_code in (429, 401, 403):
                            self._pool.mark_fail(key, resp.status_code, resp.text[:120])
                            last_err = f"key {mask(key)} HTTP {resp.status_code}"
                            continue
                        if resp.status_code != 200:
                            last_err = f"HTTP {resp.status_code}"
                            continue
                        self._pool.mark_ok(key)
                        got_any = False
                        for line in resp.iter_lines():
                            if not line or not line.startswith("data:"):
                                continue
                            import json as _json

                            chunk = _json.loads(line[5:].strip())
                            text = self._extract_text(chunk)
                            if text:
                                got_any = True
                                yield text
                        if got_any:
                            return
                        last_err = "empty_stream"
                except httpx.HTTPError as e:
                    last_err = f"network: {e}"
        raise ProviderError(last_err)

    # ------------------------------------------------------------------
    @staticmethod
    def _extract_text(data: dict) -> str | None:
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts)
            return text or None
        except (KeyError, IndexError, TypeError):
            return None

    @staticmethod
    def _block_reason(data: dict) -> str | None:
        try:
            reason = data["candidates"][0].get("finishReason")
            return f"blocked:{reason}" if reason and reason != "STOP" else None
        except (KeyError, IndexError):
            return None

    def status(self) -> dict:
        base = super().status()
        base["pool"] = self._pool.status()
        return base


def encode_image(image_bytes: bytes) -> str:
    return base64.b64encode(image_bytes).decode()
