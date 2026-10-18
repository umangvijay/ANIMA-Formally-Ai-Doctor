"""Report routes: upload+analyze (any type), list, detail, delete."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.crypto import decrypt, encrypt
from app.core.errors import ApiError, NotFoundError
from app.db.database import get_db
from app.db.models import Notification, Report, User
from app.services import accounts
from app.services.medical.report_engine import analyze_report

router = APIRouter(prefix="/api/reports", tags=["reports"])

ALLOWED_EXT = {".pdf", ".txt", ".md", ".csv", ".docx", ".png", ".jpg", ".jpeg", ".webp", ".heic", ".bmp", ".tif", ".tiff", ".json", ".xml"}


def _summary(r: Report) -> dict:
    return {
        "id": r.id,
        "filename": r.filename,
        "kind": r.kind,
        "size_bytes": r.size_bytes,
        "meta": r.meta_json or {},
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@router.post("/analyze")
async def upload_and_analyze(
    file: UploadFile = File(...),
    note: str = Form(default=""),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_settings()
    suffix = ("." + file.filename.rsplit(".", 1)[-1].lower()) if file.filename and "." in file.filename else ""
    if suffix not in ALLOWED_EXT:
        raise ApiError(415, "unsupported_file", f"Unsupported file type {suffix or '(none)'}. Allowed: {', '.join(sorted(ALLOWED_EXT))}")
    data = await file.read()
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise ApiError(413, "too_large", f"File exceeds {s.max_upload_mb} MB limit.")
    if not data:
        raise ApiError(400, "empty_file", "File is empty.")

    # per-plan daily quota (server-side)
    allowed, used, limit = accounts.check_quota(db, user, "reports")
    if not allowed:
        raise ApiError(429, "quota_exceeded", f"Daily report limit reached ({used}/{limit} on the {user.plan} plan). Upgrade or come back tomorrow.")

    # upload safety: magic-byte validation + optional ClamAV
    from app.services.upload_scan import clamav_scan, validate_upload

    ok, reason = validate_upload(data, suffix.lstrip("."), file.filename or "report")
    if not ok:
        raise ApiError(415, "unsafe_upload", reason)
    clean, av_reason = clamav_scan(data)
    if not clean:
        raise ApiError(415, "unsafe_upload", av_reason)

    mime = file.content_type or ""
    row = Report(user_id=user.id, filename=(file.filename or "report")[:300], mime=mime[:100],
                 size_bytes=len(data), kind="pending", text_enc=None, meta_json={})
    db.add(row)
    db.commit()
    db.refresh(row)

    try:
        result = await analyze_report(row.id, user.id, row.filename, mime, data, note=note[:500])
        accounts.bump_usage(db, user.id, "reports")
        try:
            from app.services.storage import archive_original

            row.meta_json = {**(row.meta_json or {}), "original": archive_original(row.filename, data, row.id)}
        except Exception:
            pass
        db.commit()
    except Exception as e:
        db.delete(row)
        db.commit()
        raise ApiError(500, "analysis_failed", f"Analysis failed: {str(e)[:200]}") from e

    # anomaly alerts: flag significant parameter shifts vs the user's history
    try:
        prev_params = {}
        for prev in db.query(Report).filter(Report.user_id == user.id, Report.id != row.id).order_by(Report.created_at.desc()).limit(10).all():
            praw = decrypt(prev.params_json_enc)
            try:
                for pm in (json.loads(praw) if praw else []):
                    prev_params.setdefault(str(pm.get("name", "")).strip(), float(pm.get("value")))
            except json.JSONDecodeError:
                continue
        alerts = []
        for prm in result.parameters:
            name, value = str(prm.get("name", "")).strip(), prm.get("value")
            try:
                value = float(value)
            except (TypeError, ValueError):
                continue
            base = prev_params.get(name)
            if base and base != 0 and abs(value - base) / max(0.001, abs(base)) >= 0.2:
                direction = "up" if value > base else "down"
                alerts.append(f"{name}: {base:g} → {value:g} ({direction})")
        if alerts:
            db.add(Notification(
                user_id=user.id, kind="anomaly", title="Significant change in your latest report",
                body="; ".join(alerts[:4])[:580],
            ))
            db.commit()
    except Exception:
        pass

    return {
        "report": _summary(row),
        "analysis": {
            "kind": result.kind,
            "headline": result.headline,
            "summary_md": result.summary_md,
            "abnormal_focus": result.abnormal_focus,
            "stable_wins": result.stable_wins,
            "trends": result.trends,
            "parameters": result.parameters,
            "possible_next_steps": result.possible_next_steps,
            "questions_for_doctor": result.questions_for_doctor,
            "vision": result.vision,
            "urgency": result.urgency,
            "confidence": result.confidence,
            "evidence": result.evidence,
            "model": result.model,
            "disclaimer": result.disclaimer,
        },
    }


@router.get("")
def list_reports(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Report)
        .filter(Report.user_id == user.id)
        .order_by(Report.created_at.desc())
        .limit(100)
        .all()
    )
    out = []
    for r in rows:
        summary = _summary(r)
        params_json = decrypt(r.params_json_enc)
        try:
            summary["parameters"] = json.loads(params_json) if params_json else []
        except json.JSONDecodeError:
            summary["parameters"] = []
        out.append(summary)
    return {"reports": out}


@router.get("/trends")
def report_trends(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Per-parameter time series across the user's reports — powers trend charts."""
    from collections import defaultdict

    rows = (
        db.query(Report)
        .filter(Report.user_id == user.id)
        .order_by(Report.created_at.asc())
        .limit(60)
        .all()
    )
    series: dict[str, list] = defaultdict(list)
    for r in rows:
        praw = decrypt(r.params_json_enc)
        try:
            params = json.loads(praw) if praw else []
        except json.JSONDecodeError:
            params = []
        for p in params:
            name = str(p.get("name", "")).strip()
            try:
                value = float(p.get("value"))
            except (TypeError, ValueError):
                continue
            if not name:
                continue
            series[f"{name}|{p.get('unit', '')}"].append({
                "date": r.created_at.isoformat() if r.created_at else None,
                "value": value,
                "status": p.get("status", ""),
            })
    out = {k: v for k, v in series.items() if len(v) >= 1}
    return {"series": out, "reports": len(rows)}


@router.get("/{report_id}")
def get_report(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.query(Report).filter(Report.id == report_id, Report.user_id == user.id).first()
    if not row:
        raise NotFoundError("Report")
    analysis = None
    raw = decrypt(row.analysis_json_enc)
    if raw:
        try:
            analysis = json.loads(raw)
        except json.JSONDecodeError:
            analysis = None
    params = None
    praw = decrypt(row.params_json_enc)
    if praw:
        try:
            params = json.loads(praw)
        except json.JSONDecodeError:
            params = None
    return {"report": _summary(row), "analysis": analysis, "parameters": params}


@router.get("/{report_id}/export")
def export_report(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Download the full analysis as a patient-readable markdown document."""
    row = db.query(Report).filter(Report.id == report_id, Report.user_id == user.id).first()
    if not row:
        raise NotFoundError("Report")
    analysis = None
    raw = decrypt(row.analysis_json_enc)
    if raw:
        try:
            analysis = json.loads(raw)
        except json.JSONDecodeError:
            analysis = None
    praw = decrypt(row.params_json_enc)
    try:
        params = json.loads(praw) if praw else []
    except json.JSONDecodeError:
        params = []

    a = analysis or {}
    lines = [
        f"# Auscula report analysis — {row.filename}",
        "",
        f"_{row.created_at.isoformat() if row.created_at else ''} · kind: {row.kind} · "
        "AI-generated, informational only — always confirm with a clinician._",
        "",
    ]
    if a.get("headline"):
        lines += [f"**{a['headline']}**", ""]
    if a.get("summary_md"):
        lines += [a["summary_md"], ""]
    if a.get("abnormal_focus"):
        lines += ["## Worth discussing with your doctor", ""]
        for x in a["abnormal_focus"]:
            lines.append(f"- **{x.get('parameter')}** {x.get('value', '')} ({x.get('direction')}): {x.get('plain_language', '')}")
        lines.append("")
    if a.get("stable_wins"):
        lines += ["## Looking good", ""] + [f"- {w}" for w in a["stable_wins"]] + [""]
    if a.get("trends"):
        lines += ["## Trends vs your history", ""] + [
            f"- {t.get('parameter')}: {t.get('from')} → {t.get('to')} ({t.get('direction')}). {t.get('note', '')}" for t in a["trends"]
        ] + [""]
    if a.get("questions_for_doctor"):
        lines += ["## Questions for your appointment", ""] + [f"- {q}" for q in a["questions_for_doctor"]] + [""]
    if params:
        lines += ["## Extracted parameters", "", "| Parameter | Value | Reference | Status |", "|---|---|---|---|"]
        lines += [f"| {p.get('name')} | {p.get('value')} {p.get('unit', '')} | {p.get('ref', '')} | {p.get('status', '')} |" for p in params]
        lines.append("")
    if a.get("disclaimer"):
        lines += ["---", "", a["disclaimer"]]
    text = "\n".join(lines) + "\n"
    return PlainTextResponse(
        text, media_type="text/markdown",
        headers={"Content-Disposition": f"attachment; filename=auscula-report-{report_id[:8]}.md"},
    )


@router.delete("/{report_id}")
def delete_report(report_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.query(Report).filter(Report.id == report_id, Report.user_id == user.id).first()
    if not row:
        raise NotFoundError("Report")
    from app.db.models import KnowledgeSource

    db.query(Report).filter(Report.id == row.id).delete()
    db.query(KnowledgeSource).filter(KnowledgeSource.name == f"report_{row.id}").delete()
    db.commit()
    return {"ok": True}
