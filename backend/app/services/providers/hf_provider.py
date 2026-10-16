"""Tier 2 — HuggingFace Inference (router.huggingface.co, OpenAI-compatible)."""
from __future__ import annotations

import json
import time

import httpx

from app.core.config import get_settings
from app.core.logging import logger
from app.services.providers.base import BaseProvider, CallContext, Generated, ProviderError

_CHAT_BASE = "https://router.huggingface.co/v1/chat/completions"


class HFProvider(BaseProvider):
    name = "hf"
    tier = 2
    supports_vision = False
    supports_json = False  # via prompt instruction only
    supports_stream = True

    def __init__(self) -> None:
        super().__init__()
        self._client = httpx.Client(timeout=90.0)
        from app.services.providers.keypool import KeyPool

        self._pool = KeyPool(get_settings().hf_token_list, "hf")

    def available(self) -> bool:
        return len(self._pool) > 0

    def _messages_payload(self, system: str, messages: list[dict], ctx: CallContext) -> dict:
        msgs = [{"role": "system", "content": system}]
        msgs += [{"role": m.get("role", "user"), "content": m.get("content", "")} for m in messages]
        payload = {
            "model": get_settings().hf_chat_model_list[0],
            "messages": msgs,
            "max_tokens": ctx.max_tokens,
            "temperature": ctx.temperature,
            "stream": False,
        }
        if ctx.json_mode:
            msgs[0]["content"] += (
                "\nRespond with ONE valid JSON object only. No markdown fences, no prose."
            )
        return payload

    def generate(self, system: str, messages: list[dict], ctx: CallContext) -> Generated:
        s = get_settings()
        keys = self._pool.candidates()
        if not keys:
            return Generated("", self.name, "", self.tier, 0, error="all_tokens_benched")
        last_err = "no_model"
        for model in s.hf_chat_model_list:
            for key in keys:
                start = time.time()
                try:
                    payload = self._messages_payload(system, messages, ctx)
                    payload["model"] = model
                    resp = self._client.post(
                        _CHAT_BASE,
                        headers={"Authorization": f"Bearer {key}"},
                        json=payload,
                    )
                    latency = int((time.time() - start) * 1000)
                    if resp.status_code == 200:
                        data = resp.json()
                        text = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
                        if text.strip():
                            self._pool.mark_ok(key)
                            self.record_success()
                            return Generated(text, self.name, model, self.tier, latency, json_mode=ctx.json_mode)
                        last_err = "empty_response"
                        continue
                    if resp.status_code in (429, 403, 401):
                        self._pool.mark_fail(key, resp.status_code, resp.text[:120])
                        last_err = f"HTTP {resp.status_code}"
                        continue
                    last_err = f"HTTP {resp.status_code}"
                except httpx.HTTPError as e:
                    last_err = f"network: {e}"
                    logger.warning("hf network error: %s", e)
        self.record_failure(last_err)
        return Generated("", self.name, "", self.tier, 0, error=last_err)

    def stream(self, system: str, messages: list[dict], ctx: CallContext):
        s = get_settings()
        keys = self._pool.candidates()
        if not keys:
            raise ProviderError("all_tokens_benched")
        payload = self._messages_payload(system, messages, ctx)
        payload["stream"] = True
        for model in s.hf_chat_model_list:
            payload["model"] = model
            for key in keys:
                try:
                    with self._client.stream(
                        "POST",
                        _CHAT_BASE,
                        headers={"Authorization": f"Bearer {key}"},
                        json=payload,
                    ) as resp:
                        if resp.status_code == 404:
                            break
                        if resp.status_code in (429, 403, 401):
                            self._pool.mark_fail(key, resp.status_code, resp.text[:120])
                            continue
                        if resp.status_code != 200:
                            continue
                        self._pool.mark_ok(key)
                        self.record_success()
                        got_any = False
                        for line in resp.iter_lines():
                            if not line.startswith("data:"):
                                continue
                            body = line[5:].strip()
                            if body == "[DONE]":
                                break
                            try:
                                chunk = json.loads(body)
                                delta = chunk["choices"][0].get("delta", {}).get("content")
                            except Exception:
                                delta = None
                            if delta:
                                got_any = True
                                yield delta
                        if got_any:
                            return
                except httpx.HTTPError as e:
                    logger.warning("hf stream error: %s", e)
        raise ProviderError("hf stream exhausted")
