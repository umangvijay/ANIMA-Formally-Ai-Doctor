"""Vertex AI Gemini provider — the Google Cloud path.

Uses Application Default Credentials: on Cloud Run / GCE / GKE the attached
service account authenticates automatically through the metadata server —
NO API key files needed. Configure VERTEX_PROJECT (and optionally
VERTEX_REGION, VERTEX_MODELS) and this provider activates alongside the
Gemini key pool as part of Tier 1.

Falls back cleanly: if google-auth isn't installed or no credentials are
found, available() returns False and routing continues to HF/local.
"""
from __future__ import annotations

import time

import httpx

from app.core.config import get_settings
from app.core.logging import logger
from app.services.providers.base import BaseProvider, CallContext, Generated, ProviderError


class VertexProvider(BaseProvider):
    name = "vertex"
    tier = 1
    supports_vision = True
    supports_json = True
    supports_stream = False

    def __init__(self) -> None:
        super().__init__()
        self._client = httpx.Client(timeout=90.0)
        self._creds = None
        self._token_ts = 0.0
        self._auth_error: str | None = None

    # ------------------------------------------------------------------
    def available(self) -> bool:
        s = get_settings()
        if not s.vertex_project:
            return False
        try:
            import google.auth  # noqa: F401

            return True
        except ImportError:
            self._auth_error = "google-auth not installed"
            return False

    def _token(self) -> str:
        now = time.time()
        if self._creds is None or now - self._token_ts > 3000:
            from google.auth import default
            from google.auth.transport.requests import Request

            creds, project = default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
            creds.refresh(Request())
            self._creds = creds
            self._token_ts = now
        return self._creds.token

    def _endpoint(self, model: str) -> str:
        s = get_settings()
        return (
            f"https://{s.vertex_region}-aiplatform.googleapis.com/v1/"
            f"projects/{s.vertex_project}/locations/{s.vertex_region}/"
            f"publishers/google/models/{model}:generateContent"
        )

    # ------------------------------------------------------------------
    def generate(self, system: str, messages: list[dict], ctx: CallContext) -> Generated:
        s = get_settings()
        start = time.time()
        try:
            token = self._token()
        except Exception as e:
            self._auth_error = str(e)[:200]
            self.record_failure(self._auth_error)
            return Generated("", self.name, "", self.tier, 0, error=f"auth: {self._auth_error}")

        last_err = "no_model"
        for model in s.vertex_models.split(","):
            model = model.strip()
            if not model:
                continue
            try:
                payload: dict = {
                    "system_instruction": {"parts": [{"text": system}]},
                    "contents": [
                        {
                            "role": "model" if m.get("role") == "assistant" else "user",
                            "parts": [{"text": m.get("content", "")}],
                        }
                        for m in messages
                    ],
                    "generationConfig": {"temperature": ctx.temperature, "maxOutputTokens": ctx.max_tokens},
                }
                if ctx.json_mode:
                    payload["generationConfig"]["responseMimeType"] = "application/json"
                resp = self._client.post(
                    self._endpoint(model),
                    headers={"Authorization": f"Bearer {token}"},
                    json=payload,
                )
                latency = int((time.time() - start) * 1000)
                if resp.status_code == 200:
                    data = resp.json()
                    try:
                        parts = data["candidates"][0]["content"]["parts"]
                        text = "".join(p.get("text", "") for p in parts)
                    except (KeyError, IndexError, TypeError):
                        text = ""
                    if text.strip():
                        self.record_success()
                        return Generated(text, self.name, model, self.tier, latency, json_mode=ctx.json_mode)
                    last_err = "empty_response"
                    continue
                if resp.status_code == 404:
                    last_err = f"model {model} not found in {s.vertex_region}"
                    continue
                last_err = f"HTTP {resp.status_code}: {resp.text[:150]}"
                self.record_failure(last_err)
            except httpx.HTTPError as e:
                last_err = f"network: {e}"
                logger.warning("vertex network error: %s", e)
        return Generated("", self.name, "", self.tier, 0, error=last_err)

    def generate_vision(self, system: str, prompt: str, image_b64: str, mime: str, ctx: CallContext) -> Generated:
        s = get_settings()
        start = time.time()
        try:
            token = self._token()
        except Exception as e:
            return Generated("", self.name, "", self.tier, 0, error=f"auth: {e}")

        for model in s.vertex_models.split(","):
            model = model.strip()
            if not model:
                continue
            payload = {
                "system_instruction": {"parts": [{"text": system}]},
                "contents": [{
                    "role": "user",
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": mime, "data": image_b64}},
                    ],
                }],
                "generationConfig": {"temperature": ctx.temperature, "maxOutputTokens": ctx.max_tokens},
            }
            try:
                resp = self._client.post(
                    self._endpoint(model),
                    headers={"Authorization": f"Bearer {token}"},
                    json=payload,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    try:
                        parts = data["candidates"][0]["content"]["parts"]
                        text = "".join(p.get("text", "") for p in parts)
                    except (KeyError, IndexError, TypeError):
                        text = ""
                    if text.strip():
                        self.record_success()
                        return Generated(text, self.name, model, self.tier, int((time.time() - start) * 1000), json_mode=ctx.json_mode)
            except httpx.HTTPError as e:
                logger.warning("vertex vision error: %s", e)
        return Generated("", self.name, "", self.tier, 0, error="vertex vision failed")

    def status(self) -> dict:
        base = super().status()
        base["project"] = get_settings().vertex_project
        base["region"] = get_settings().vertex_region
        base["auth_error"] = self._auth_error
        return base
