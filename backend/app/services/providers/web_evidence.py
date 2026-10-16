"""Live web evidence: WHO Disease Outbreak News + CDC newsroom RSS, PubMed search.

All parsing is stdlib (xml.etree) — no extra dependencies. Every item keeps its
source URL so answers can cite live web evidence.
"""
from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

import httpx

from app.core.config import get_settings
from app.core.logging import logger


@dataclass
class EvidenceItem:
    title: str
    url: str
    source: str  # who | cdc | pubmed | openfda
    published: str = ""
    summary: str = ""
    kind: str = "web"  # web | knowledge | report | drug
    meta: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source,
            "published": self.published,
            "summary": self.summary[:500],
            "kind": self.kind,
        }


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


class WebEvidence:
    def __init__(self) -> None:
        self._client = httpx.Client(timeout=20.0, follow_redirects=True)
        self._cache: dict[str, tuple[float, list[EvidenceItem]]] = {}
        self._ttl = 1800.0
        self.last_error: str | None = None
        self.last_fetch_ts: float | None = None

    def _fetch(self, url: str) -> bytes | None:
        try:
            resp = self._client.get(url, headers={"User-Agent": "Auscula/1.0 (health research)"})
            if resp.status_code == 200:
                self.last_error = None
                return resp.content
            self.last_error = f"HTTP {resp.status_code} for {url.split('/')[2]}"
            return None
        except httpx.HTTPError as e:
            self.last_error = str(e)[:150]
            return None

    # ------------------------------------------------------------------
    def who_outbreaks(self, max_items: int = 12) -> list[EvidenceItem]:
        cached = self._cache_get("who")
        if cached is not None:
            return cached[:max_items]
        raw = self._fetch(get_settings().who_rss)
        items: list[EvidenceItem] = []
        if raw:
            try:
                root = ET.fromstring(raw)
                for item in root.iter("item"):
                    title = _strip_html(item.findtext("title", ""))
                    link = (item.findtext("link") or "").strip()
                    desc = _strip_html(item.findtext("description", ""))
                    pub = _strip_html(item.findtext("pubDate", ""))
                    if title and link:
                        items.append(
                            EvidenceItem(title, link, "who", pub, desc, "web")
                        )
            except ET.ParseError as e:
                self.last_error = f"who rss parse: {e}"
        self._cache_put("who", items)
        return items[:max_items]

    def cdc_news(self, max_items: int = 12) -> list[EvidenceItem]:
        cached = self._cache_get("cdc")
        if cached is not None:
            return cached[:max_items]
        raw = self._fetch(get_settings().cdc_rss)
        items: list[EvidenceItem] = []
        if raw:
            try:
                root = ET.fromstring(raw)
                for item in root.iter("item"):
                    title = _strip_html(item.findtext("title", ""))
                    link = (item.findtext("link") or "").strip()
                    desc = _strip_html(item.findtext("description", ""))
                    pub = _strip_html(item.findtext("pubDate", ""))
                    if title and link:
                        items.append(EvidenceItem(title, link, "cdc", pub, desc, "web"))
            except ET.ParseError as e:
                self.last_error = f"cdc rss parse: {e}"
        self._cache_put("cdc", items)
        return items[:max_items]

    def pubmed_search(self, query: str, max_results: int = 5) -> list[EvidenceItem]:
        if not query.strip():
            return []
        key = f"pubmed:{query.lower()}"
        cached = self._cache_get(key)
        if cached is not None:
            return cached[:max_results]
        s = get_settings()
        items: list[EvidenceItem] = []
        base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
        term = f"{query} AND (clinical OR outbreak OR guideline OR study)[Title/Abstract]"
        try:
            resp = self._client.get(
                f"{base}/esearch.fcgi",
                params={"db": "pubmed", "term": term, "retmax": max_results, "sort": "date", "retmode": "json", "email": s.pubmed_email},
            )
            if resp.status_code == 200:
                ids = resp.json().get("esearchresult", {}).get("idlist", [])
                if ids:
                    resp2 = self._client.get(
                        f"{base}/esummary.fcgi",
                        params={"db": "pubmed", "id": ",".join(ids), "retmode": "json", "email": s.pubmed_email},
                    )
                    if resp2.status_code == 200:
                        docs = resp2.json().get("result", {})
                        for pid in ids:
                            doc = docs.get(pid)
                            if doc:
                                items.append(
                                    EvidenceItem(
                                        title=doc.get("title", ""),
                                        url=f"https://pubmed.ncbi.nlm.nih.gov/{pid}/",
                                        source="pubmed",
                                        published=doc.get("pubdate", ""),
                                        summary="; ".join(a.get("name", "") for a in doc.get("authors", [])[:3]),
                                        kind="web",
                                    )
                                )
        except httpx.HTTPError as e:
            self.last_error = f"pubmed: {e}"
        self._cache_put(key, items)
        return items[:max_results]

    def matching_feed_items(self, keywords: list[str]) -> list[EvidenceItem]:
        """WHO/CDC items whose titles/summaries match any keyword."""
        if not keywords:
            return []
        kws = [k.lower() for k in keywords if len(k) > 3]
        out: list[EvidenceItem] = []
        for item in self.who_outbreaks(25) + self.cdc_news(25):
            hay = (item.title + " " + item.summary).lower()
            if any(k in hay for k in kws):
                out.append(item)
        return out[:6]

    # ------------------------------------------------------------------
    def _cache_get(self, key: str) -> list[EvidenceItem] | None:
        hit = self._cache.get(key)
        if hit and time.time() - hit[0] < self._ttl:
            return hit[1]
        return None

    def _cache_put(self, key: str, items: list[EvidenceItem]) -> None:
        self.last_fetch_ts = time.time()
        if not items:
            return  # never cache empty results — transient failures should retry
        self._cache[key] = (time.time(), items)

    def trials_search(self, query: str = "new drug approval", max_items: int = 5) -> list[EvidenceItem]:
        """ClinicalTrials.gov API v2 (no key) — recent studies for a query.
        Feeds the medicines/surgery-techniques watcher in the self-evolve loop."""
        cache_key = f"trials:{query}:{max_items}"
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached
        items: list[EvidenceItem] = []
        try:
            import httpx

            resp = httpx.get(
                "https://clinicaltrials.gov/api/v2/studies",
                params={
                    "query.term": query,
                    "filter.advanced": "AREA[StartDate]RANGE[2024-01-01,MAX]",
                    "pageSize": max(3, min(10, max_items)),
                    "fields": "protocolSection.identificationModule,protocolSection.statusModule,protocolSection.briefSummary",
                    "sort": "StartDate:desc",
                },
                timeout=15,
            )
            studies = (resp.json() or {}).get("studies", [])
            for st in studies:
                ident = (st.get("protocolSection") or {}).get("identificationModule") or {}
                status = ((st.get("protocolSection") or {}).get("statusModule") or {}).get("overallStatus", "")
                summary = (st.get("protocolSection") or {}).get("briefSummary") or ""
                nct = ident.get("nctId", "")
                items.append(EvidenceItem(
                    title=f"{ident.get('briefTitle', 'Trial')[:120]} ({status})",
                    url=f"https://clinicaltrials.gov/study/{nct}" if nct else "https://clinicaltrials.gov",
                    source="trial", kind="trial",
                    summary=_strip_html(summary)[:400],
                ))
        except Exception as e:
            logger.debug("clinicaltrials fetch failed: %s", e)
        self._cache_put(cache_key, items)
        return items

    def status(self) -> dict:

        return {
            "service": "web_evidence",
            "last_fetch_ts": self.last_fetch_ts,
            "last_error": self.last_error,
            "cached_feeds": list(self._cache.keys()),
        }


web_evidence = WebEvidence()
