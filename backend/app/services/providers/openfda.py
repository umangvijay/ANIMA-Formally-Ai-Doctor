"""Live OpenFDA client — drug labels, adverse events, recalls. Cached, keyed."""
from __future__ import annotations

import time
from collections import defaultdict

import httpx

from app.core.config import get_settings
from app.core.logging import logger



# International→US ingredient names: FDA data uses USAN spellings, so
# "paracetamol" (UK/India) must resolve to "acetaminophen" or the lookup 404s.
_SYNONYMS = {
    "paracetamol": "acetaminophen",
    "calpol": "acetaminophen",
    "dolo": "acetaminophen",
    "crocin": "acetaminophen",
    "saridon": "acetaminophen",
    "combiflam": "ibuprofen",
    "brufen": "ibuprofen",
    "augmentin": "amoxicillin",
    "meftal": "mefenamic acid",
    "aspirin": "aspirin",
}


def _synonym(drug: str) -> str:
    d = (drug or "").strip().lower()
    return _SYNONYMS.get(d, drug)


class OpenFDA:
    def __init__(self) -> None:
        self._cache: dict[str, tuple[float, object]] = {}
        self._ttl = 3600.0
        self._client = httpx.Client(timeout=30.0)
        self.last_error: str | None = None
        self.calls_ok = 0
        self.calls_total = 0

    def available(self) -> bool:
        return True  # works without a key at low volume; key raises limits

    def _get(self, path: str, params: dict, cache_key: str) -> dict | None:
        now = time.time()
        hit = self._cache.get(cache_key)
        if hit and now - hit[0] < self._ttl:
            return hit[1]
        s = get_settings()
        params = {**params, "limit": params.get("limit", 3)}
        if s.open_fda_api_key:
            params["api_key"] = s.open_fda_api_key
        self.calls_total += 1
        try:
            resp = self._client.get(f"{s.openfda_base}{path}", params=params)
            if resp.status_code == 200:
                data = resp.json()
                self._cache[cache_key] = (now, data)
                self.calls_ok += 1
                self.last_error = None
                return data
            if resp.status_code == 404:
                self._cache[cache_key] = (now, {"results": []})
                return {"results": []}
            self.last_error = f"HTTP {resp.status_code}"
            logger.debug("openfda %s -> %s", path, self.last_error)
            return None
        except httpx.HTTPError as e:
            self.last_error = str(e)[:200]
            return None

    # ------------------------------------------------------------------
    def drug_label(self, drug: str) -> dict | None:
        return self._get(
            "/drug/label.json",
            {"search": f'openfda.generic_name:"{_synonym(drug)}" OR openfda.brand_name:"{_synonym(drug)}"'},
            f"label:{drug.lower()}",
        )

    def adverse_events(self, drug: str) -> dict | None:
        return self._get(
            "/drug/event.json",
            {"search": f'patient.drug.medicinalproduct:"{drug}"', "count": "patient.reaction.reactionmeddrapt.exact"},
            f"event:{drug.lower()}",
        )

    def recent_recalls(self, limit: int = 10) -> list[dict]:
        data = self._get("/drug/enforcement.json", {"sort": "report_date:desc", "limit": limit}, f"recalls:{limit}")
        return (data or {}).get("results", [])

    # ------------------------------------------------------------------
    def summarize_for_context(self, drug: str) -> str | None:
        """Compact, LLM-ready summary of live FDA data for one drug."""
        label = self.drug_label(drug)
        if not label or not label.get("results"):
            return None
        r = label["results"][0]
        parts = [f"OpenFDA label data for {drug}:"]
        for field, cap in (
            ("indications_and_usage", 400),
            ("warnings", 400),
            ("adverse_reactions", 300),
            ("drug_interactions", 300),
            ("dosage_and_administration", 250),
        ):
            val = r.get(field)
            if val:
                txt = (val[0] if isinstance(val, list) else str(val)).strip()
                if txt:
                    parts.append(f"- {field.replace('_', ' ').title()}: {txt[:cap]}")
        events = self.adverse_events(drug)
        if events and events.get("results"):
            top = ", ".join(
                f"{e['term']} ({e['count']})" for e in events["results"][:6] if e.get("term")
            )
            if top:
                parts.append(f"- Most reported adverse events: {top}")
        return "\n".join(parts)

    def status(self) -> dict:
        return {
            "service": "openfda",
            "api_key_present": bool(get_settings().open_fda_api_key),
            "calls_total": self.calls_total,
            "calls_ok": self.calls_ok,
            "last_error": self.last_error,
        }


openfda = OpenFDA()
