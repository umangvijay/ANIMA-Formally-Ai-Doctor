"""Image analysis: medical report photos and radiology images.

Vision chain: Gemini (tier 1, multimodal) → HuggingFace inference (tier 2,
classification labels) → honest local fallback (metadata only, no made-up
findings).
"""
from __future__ import annotations

import base64
import json
import re

from app.core.config import get_settings
from app.core.logging import logger
from app.services.medical import prompts
from app.services.providers.base import CallContext
from app.services.providers.router import router


def _parse_json_loose(text: str) -> dict | None:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.S)
    s, e = text.find("{"), text.rfind("}")
    if s == -1 or e <= s:
        return None
    try:
        return json.loads(text[s : e + 1])
    except json.JSONDecodeError:
        return None


def analyze_image(image_bytes: bytes, mime: str, note: str = "") -> dict:
    b64 = base64.b64encode(image_bytes).decode()
    ctx = CallContext(intent="vision", has_image=True, json_mode=True, temperature=0.2, max_tokens=1800)
    prompt = "Analyze this medical image per your instructions." + (f"\nUser note: {note}" if note else "")
    gen, decision = router.generate_vision(prompts.VISION_SYSTEM, prompt, b64, mime, ctx)
    parsed = _parse_json_loose(gen.text) if gen.ok else None
    if parsed:
        parsed["_model"] = {"provider": gen.provider, "model": gen.model, "tier": gen.tier, "routing": decision.reason}
        return parsed

    # HF inference fallback for radiographs (classification labels)
    if mime.startswith("image/") and not gen.ok:
        labels = _hf_image_classification(image_bytes)
        if labels:
            return {
                "image_type": "xray",
                "readable_text": "",
                "observations": [f"HF classifier signal: {l}" for l in labels],
                "quality_notes": "classification-only fallback; no generative analysis available",
                "caveat": "These are model class probabilities, not a diagnosis.",
                "confidence": 0.3,
                "_model": {"provider": "hf-classifier", "model": get_settings().hf_vision_model_list[0], "tier": 2},
            }

    return {
        "image_type": "other",
        "readable_text": "",
        "observations": [],
        "quality_notes": "no vision-capable model available; image stored for manual review",
        "caveat": "Add a Gemini key (tier 1) for image understanding. Nothing was invented here.",
        "confidence": 0.0,
        "_model": {"provider": "none", "tier": 3},
    }


def _hf_image_classification(image_bytes: bytes) -> list[str]:
    s = get_settings()
    if not s.hf_token:
        return []
    try:
        import httpx

        for model in s.hf_vision_model_list:
            try:
                resp = httpx.post(
                    f"https://router.huggingface.co/hf-inference/models/{model}",
                    headers={"Authorization": f"Bearer {s.hf_token}"},
                    content=image_bytes,
                    timeout=45.0,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    if isinstance(data, list) and data:
                        top = data[0] if isinstance(data[0], list) else data
                        return [f"{d.get('label')} ({d.get('score', 0):.2f})" for d in top[:4] if isinstance(d, dict)]
            except httpx.HTTPError:
                continue
    except Exception as e:
        logger.debug("hf vision failed: %s", e)
    return []
