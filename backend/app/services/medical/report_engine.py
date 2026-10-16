"""Report analysis engine: any medical report type + patient history awareness.

Pipeline: extract text (or run vision) → detect kind → deterministic parameter
extraction → history trends → LLM synthesis with retrieved knowledge + live
FDA context → encrypted persistence.
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from dataclasses import dataclass, field

from app.core.crypto import decrypt, encrypt
from app.core.logging import logger
from app.db.database import session_scope
from app.db.models import Report
from app.services.medical import prompts, safety
from app.services.medical.guardrails import guard_output
from app.services.medical.image_analysis import analyze_image
from app.services.medical.paramextract import detect_kind, extract_parameters
from app.services.providers.openfda import openfda
from app.services.providers.base import CallContext
from app.services.providers.router import router
from app.services.rag.indexer import indexer
from app.services.rag.retriever import retrieve


@dataclass
class AnalysisResult:
    report_id: str
    kind: str
    headline: str = ""
    summary_md: str = ""
    abnormal_focus: list = field(default_factory=list)
    stable_wins: list = field(default_factory=list)
    trends: list = field(default_factory=list)
    parameters: list = field(default_factory=list)
    possible_next_steps: list = field(default_factory=list)
    questions_for_doctor: list = field(default_factory=list)
    vision: dict | None = None
    urgency: str = "routine"
    confidence: float = 0.5
    evidence: list = field(default_factory=list)
    model: dict = field(default_factory=dict)
    disclaimer: str = ""


# ---------------------------------------------------------------- file → text
def extract_text_from_bytes(data: bytes, mime: str, filename: str) -> str:
    suffix = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()
    if mime == "application/pdf" or suffix == "pdf":
        return _pdf_text(data)
    if suffix == "docx" or "wordprocessingml" in mime:
        return _docx_text(data)
    if suffix in ("txt", "md", "csv", "json", "xml", "html", "htm") or mime.startswith("text/"):
        return data.decode("utf-8", "replace")
    if suffix in ("png", "jpg", "jpeg", "webp", "heic", "bmp", "tif", "tiff") or mime.startswith("image/"):
        return ""  # handled by vision path
    # last try: decode as text
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return ""


def _pdf_text(data: bytes) -> str:
    import io

    text = ""
    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
            text = "\n\n".join(pages)
    except Exception as e:
        logger.debug("pdfplumber failed: %s", e)
    if len(text.strip()) < 30:
        try:
            from PyPDF2 import PdfReader

            reader = PdfReader(io.BytesIO(data))
            text = "\n\n".join((p.extract_text() or "") for p in reader.pages)
        except Exception as e:
            logger.debug("PyPDF2 failed: %s", e)
    return text


def _docx_text(data: bytes) -> str:
    import io

    try:
        import docx

        document = docx.Document(io.BytesIO(data))
        return "\n".join(p.text for p in document.paragraphs if p.text.strip())
    except Exception as e:
        logger.debug("docx failed: %s", e)
        return ""


def _parse_json_loose(text: str) -> dict | None:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.S)
    s, e = text.find("{"), text.rfind("}")
    if s == -1 or e <= s:
        return None
    try:
        return json.loads(text[s : e + 1])
    except json.JSONDecodeError:
        try:
            return json.loads(re.sub(r",\s*([}\]])", r"\1", text[s : e + 1]))
        except json.JSONDecodeError:
            return None


# ---------------------------------------------------------------- analysis
async def analyze_report(
    report_id: str,
    user_id: str,
    filename: str,
    mime: str,
    data: bytes,
    note: str = "",
) -> AnalysisResult:
    t0 = time.time()
    is_image = mime.startswith("image/") or filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".heic", ".bmp", ".tif", ".tiff"))
    text = "" if is_image else extract_text_from_bytes(data, mime, filename)
    vision: dict | None = None

    if is_image or len(text.strip()) < 40:
        vision = await asyncio.to_thread(analyze_image, data, mime or "image/png", note)
        if vision.get("readable_text") and not text:
            text = vision["readable_text"]

    kind = detect_kind(text) if text else (vision.get("image_type", "other") if vision else "other")
    extraction = extract_parameters(text) if text else None

    # patient history: prior reports
    history_block = await asyncio.to_thread(_history_block, user_id, report_id)

    # retrieval + FDA in parallel
    drug = safety.mentions_drug(text[:4000]) or safety.mentions_drug(note)

    async def _retrieval():
        q = f"{kind} report {note} " + " ".join(p.name for p in (extraction.params if extraction else [])[:8]) or text[:200]
        return await asyncio.to_thread(retrieve, q or "medical report", 8, None)

    async def _fda():
        return await asyncio.to_thread(openfda.summarize_for_context, drug) if drug else None

    try:
        retrieval, fda_text = await asyncio.gather(_retrieval(), _fda())
    except Exception:
        retrieval, fda_text = retrieve(text[:500] or "medical report", 6, None), None

    ctx = CallContext(
        intent="report",
        has_image=is_image,
        has_drug=bool(drug),
        prompt_chars=len(text) + retrieval.total_tokens_approx * 4,
        json_mode=True,
        temperature=0.3,
        max_tokens=2600,
    )

    extracted_block = extraction.as_lines() if extraction else "None"
    fda_block = fda_text or ""
    vision_block = json.dumps({k: v for k, v in vision.items() if not k.startswith("_")}, ensure_ascii=False) if vision else ""

    user_prompt = prompts.build_report_user_prompt(text[:9000], extracted_block, history_block, retrieval.context_text, fda_block, vision_block)
    gen, decision = await asyncio.to_thread(router.generate, prompts.REPORT_SYSTEM, [{"role": "user", "content": user_prompt}], ctx)
    parsed = _parse_json_loose(gen.text) if gen.ok else None
    if gen.ok and parsed is None:
        repair = await asyncio.to_thread(
            router.generate,
            prompts.REPORT_SYSTEM,
            [{"role": "user", "content": user_prompt},
             {"role": "assistant", "content": gen.text[:2000]},
             {"role": "user", "content": "Return ONLY the corrected JSON object."}],
            ctx,
        )
        if repair[0].ok:
            gen, parsed = repair[0], _parse_json_loose(repair[0].text)

    parameters = [p.__dict__ for p in extraction.params] if extraction else []
    # guardrails: sanitize AI interpretation before persisting/showing
    if parsed and parsed.get("summary_md"):
        og = guard_output(str(parsed["summary_md"]), evidence_count=len(retrieval.evidence))
        parsed["summary_md"] = og.cleaned_text
    if parsed:
        pass
        result = AnalysisResult(
            report_id=report_id,
            kind=str(parsed.get("kind_detected", kind)),
            headline=str(parsed.get("headline", "")),
            summary_md=str(parsed.get("summary_md", "")),
            abnormal_focus=parsed.get("abnormal_focus") or [],
            stable_wins=parsed.get("stable_wins") or [],
            trends=parsed.get("trends") or [],
            parameters=parameters,
            possible_next_steps=parsed.get("possible_next_steps") or [],
            questions_for_doctor=parsed.get("questions_for_doctor") or [],
            vision=vision,
            urgency=safety.escalate(str(parsed.get("urgency", "routine")), "routine"),
            confidence=float(parsed.get("confidence", 0.5) or 0.5),
            evidence=[e for e in (ev.as_dict() for ev in retrieval.evidence[:5])],
            model={
                "provider": gen.provider,
                "model": gen.model,
                "tier": gen.tier,
                "routing_reason": decision.reason,
                "total_latency_ms": int((time.time() - t0) * 1000),
            },
            disclaimer=safety.DISCLAIMER_REPORT,
        )
    else:
        # Tier-3 composition: fully driven by the deterministic extraction + retrieval,
        # so the interpretation stays real and report-specific even with zero cloud keys.
        abn = [p for p in (extraction.params if extraction else []) if p.status != "normal"]
        ok = [p for p in (extraction.params if extraction else []) if p.status == "normal"]
        focus_terms = ", ".join(sorted({p.name for p in abn})[:6]) or "the tested parameters"
        lines = [
            f"This {kind.replace('_', ' ')} was read against the reference ranges printed on it.",
            "",
            f"**{len(abn)} of {len(abn) + len(ok)} extracted parameters fall outside their reference range** ({focus_terms}).",
        ]
        for p in abn[:10]:
            lines.append(f"- **{p.name}** is {p.status} at {p.value} {p.unit} (reference {p.ref})")
        if ok:
            lines += ["", f"Within range: {', '.join(p.name for p in ok[:10])}."]
        if retrieval.evidence:
            src = next((e for e in retrieval.evidence if e.kind == 'knowledge'), retrieval.evidence[0])
            lines += ["", f"Relevant background from the knowledge index — *{src.title or src.source}*: {src.text[:280]}…"]
        lines += ["", "Bring this report to a clinician: patterns across several values (as here) need someone who can examine you."]
        result = AnalysisResult(
            report_id=report_id,
            kind=kind,
            headline=f"{len(abn)} parameters flagged outside reference ranges" if abn else "All extracted parameters within reference ranges",
            summary_md="\n".join(lines),
            abnormal_focus=[
                {"parameter": p.name, "value": f"{p.value} {p.unit}", "direction": p.status,
                 "plain_language": f"{p.status.title()} against the printed reference ({p.ref})."}
                for p in abn[:8]
            ],
            stable_wins=[f"{p.name} within range" for p in ok[:8]],
            parameters=parameters,
            trends=[],
            vision=vision,
            urgency="soon" if len(abn) >= 4 else "routine",
            confidence=0.4,
            evidence=[e.as_dict() for e in retrieval.evidence[:5]],
            model={
                "provider": gen.provider if gen.ok else "none",
                "tier": gen.tier,
                "routing_reason": decision.reason + " (offline composition from deterministic extraction)",
                "total_latency_ms": int((time.time() - t0) * 1000),
            },
            disclaimer=safety.DISCLAIMER_REPORT,
        )

    # persist encrypted analysis + index the report text
    _persist_analysis(report_id, result, text)
    if text and len(text) > 80:
        await asyncio.to_thread(indexer.ingest_user_report, user_id, report_id, text, filename)
    return result


def _history_block(user_id: str, exclude_report_id: str, max_reports: int = 4) -> str:
    with session_scope() as db:
        rows = (
            db.query(Report)
            .filter(Report.user_id == user_id, Report.id != exclude_report_id)
            .order_by(Report.created_at.desc())
            .limit(max_reports)
            .all()
        )
        blocks = []
        for r in rows:
            created = r.created_at.strftime("%Y-%m-%d") if r.created_at else "?"
            params_json = decrypt(r.params_json_enc)
            try:
                params = json.loads(params_json) if params_json else []
            except json.JSONDecodeError:
                params = []
            line = f"- {created} ({r.kind}): "
            line += "; ".join(f"{p.get('name')}={p.get('value')}{p.get('unit','')}" for p in params[:10] if isinstance(p, dict))
            blocks.append(line)
        return "\n".join(blocks) if blocks else ""


def _persist_analysis(report_id: str, result: AnalysisResult, text: str) -> None:
    try:
        with session_scope() as db:
            row = db.query(Report).filter(Report.id == report_id).first()
            if row:
                row.kind = result.kind
                row.analysis_json_enc = encrypt(json.dumps(result.__dict__, default=str))
                row.params_json_enc = encrypt(json.dumps(result.parameters))
                row.text_enc = encrypt(text[:40000])
    except Exception:
        logger.exception("failed to persist analysis")
