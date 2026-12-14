"""Feedback (RLHF), knowledge index, system status, content & public routes."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.crypto import encrypt
from app.db.database import get_db
from app.db.models import ContactMessage, EmergingTopic, Feedback, HealthEvent, KnowledgeSource, User
from app.db.models import ChatMessage
from app.services.content.content_service import all_blocks, get_block, seed_if_empty

router = APIRouter(tags=["feedback"])


class FeedbackIn(BaseModel):
    message_id: str = Field(min_length=1, max_length=64)
    rating: int  # +1 or -1
    reason: str = Field(default="", max_length=500)


@router.post("/api/feedback")
def post_feedback(body: FeedbackIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.learning.feedback import record_feedback

    result = record_feedback(db, user.id, body.message_id, body.rating, body.reason)
    if not result.get("ok"):
        from app.core.errors import NotFoundError

        raise NotFoundError("Message")
    db.commit()
    return result


@router.get("/api/me/summary")
def me_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Personal health digest: activity counts, latest flagged values and
    parameter trend directions — shown on the chat welcome panel."""
    import json as _json

    from app.core.crypto import decrypt
    from app.db.models import Report

    reports = (
        db.query(Report)
        .filter(Report.user_id == user.id)
        .order_by(Report.created_at.desc())
        .limit(10)
        .all()
    )
    latest_abnormal = []
    trends = []
    if reports:
        latest = reports[0]
        try:
            analysis = _json.loads(decrypt(latest.analysis_json_enc) or "{}")
        except _json.JSONDecodeError:
            analysis = {}
        latest_abnormal = [
            {"parameter": x.get("parameter"), "value": x.get("value"),
             "direction": x.get("direction"), "plain_language": x.get("plain_language", "")}
            for x in (analysis.get("abnormal_focus") or [])[:4]
        ]
        # direction from the first two occurrences of each parameter across reports
        series: dict = {}
        for r in reversed(reports):
            try:
                params = _json.loads(decrypt(r.params_json_enc) or "[]")
            except _json.JSONDecodeError:
                params = []
            for prm in params:
                key = str(prm.get("name", "")).strip()
                try:
                    val = float(prm.get("value"))
                except (TypeError, ValueError):
                    continue
                series.setdefault(key, []).append(val)
        for key, vals in series.items():
            if len(vals) >= 2 and vals[0] != vals[-1]:
                trends.append({"parameter": key, "from": vals[0], "to": vals[-1],
                               "direction": "up" if vals[-1] > vals[0] else "down"})
        trends = trends[:6]
    chats = db.query(ChatMessage).filter(ChatMessage.user_id == user.id, ChatMessage.role == "user").count()
    return {
        "reports": len(reports),
        "messages": chats,
        "last_report_at": reports[0].created_at.isoformat() if reports else None,
        "latest_abnormal": latest_abnormal,
        "trends": trends,
    }


@router.get("/api/feedback/export")
def export_feedback(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.learning.feedback import export_dpo_pairs

    if user.role != "admin":
        from app.core.errors import ApiError

        raise ApiError(403, "forbidden", "Admin only")
    return export_dpo_pairs(db)


# ------------------------------------------------------------------ knowledge
knowledge_router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


@knowledge_router.get("/status")
def knowledge_status(db: Session = Depends(get_db)):
    from app.services.rag.index_state import index_state
    from app.services.rag.store import count
    from app.services.rag.embeddings import embeddings

    sources = db.query(KnowledgeSource).order_by(KnowledgeSource.name).all()
    return {
        "index": index_state.snapshot(),
        "vector_count": count(),
        "embedding_backend": embeddings.status(),
        "sources": [
            {
                "name": s.name,
                "kind": s.kind,
                "status": s.status,
                "detail": s.detail,
                "chunk_count": s.chunk_count,
                "ingested_at": s.ingested_at.isoformat() if s.ingested_at else None,
            }
            for s in sources
        ],
    }


def _require_admin(user: User) -> None:
    if user.role != "admin":
        from app.core.errors import ApiError

        raise ApiError(403, "forbidden", "Admin only")


@knowledge_router.post("/rebuild")
def rebuild(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _require_admin(user)
    from app.services.rag.indexer import indexer

    return indexer.build(full=True, background=True)


@knowledge_router.post("/evolve")
def evolve_now(user: User = Depends(get_current_user)):
    _require_admin(user)
    from app.services.learning.self_evolve import run_evolution

    return run_evolution()


@knowledge_router.get("/lookup")
def knowledge_lookup(q: str, db: Session = Depends(get_db)):
    """Public, read-only topical lookup (top-3 grounded snippets) — powers the
    3D hero's organ knowledge cards. Globally rate-limited by middleware."""
    query = (q or "").strip()[:80]
    if len(query) < 2:
        raise ApiError(422, "bad_query", "Query too short")
    from app.services.rag.retriever import retrieve

    res = retrieve(query, 3, None, kinds=["knowledge", "web"])
    return {"query": query, "snippets": [e.as_dict() for e in res.evidence[:3]]}


@knowledge_router.get("/emerging")
def emerging_topics(db: Session = Depends(get_db)):
    rows = db.query(EmergingTopic).order_by(EmergingTopic.first_seen.desc()).limit(25).all()
    return {
        "topics": [
            {"id": r.id, "title": r.title, "url": r.url, "source": r.source,
             "novelty": r.novelty, "summary": r.summary[:300],
             "first_seen": r.first_seen.isoformat() if r.first_seen else None}
            for r in rows
        ]
    }


# ------------------------------------------------------------------ system
system_router = APIRouter(prefix="/api/system", tags=["system"])


@system_router.get("/status")
def system_status():
    from app.core.crypto import key_fingerprint
    from app.services.learning.bandit import bandit
    from app.services.providers.openfda import openfda
    from app.services.providers.web_evidence import web_evidence
    from app.services.providers.router import router as tier_router

    return {
        "app": "Auscula",
        "tiers": tier_router.status(),
        "openfda": openfda.status(),
        "web_evidence": web_evidence.status(),
        "encryption_key_fingerprint": key_fingerprint(),
        "bandit": bandit.stats_view(),
    }


@system_router.get("/agents")
def agent_status(request: Request):
    """Process-local liveness, not a claim that providers or tasks succeeded."""
    from app.core.config import get_settings
    from app.services.learning.self_heal import health_snapshot

    s = get_settings()
    workers = getattr(request.app.state, "background_workers", {})
    rows = []
    for name, label in (("monitor", "Self-healing monitor"), ("evolver", "Knowledge evolver"), ("scheduler", "Automation scheduler")):
        worker = workers.get(name)
        state = "disabled" if not s.run_background_loops else "running" if worker and worker.is_alive() else "stopped"
        rows.append({"id": name, "label": label, "state": state})
    return {
        "scope": "this API process",
        "workers": rows,
        "last_monitor_check": health_snapshot()["ts"],
        "request_agents": [
            {"id": "reasoning", "state": "on_demand", "detail": "Runs during symptom requests; local fallback when no LLM is available."},
            {"id": "verifier", "state": "disabled" if s.verifier_agent == "off" else "on_demand", "detail": "Runs only when enabled and a cloud provider is available."},
        ],
    }


@system_router.get("/health")
def system_health(db: Session = Depends(get_db)):
    from app.services.learning.self_heal import health_snapshot

    events = db.query(HealthEvent).order_by(HealthEvent.created_at.desc()).limit(30).all()
    report = health_snapshot()
    return {
        "checks": report["checks"],
        "healthy": report["healthy"],
        "repaired_now": [],
        "last_checked": report["ts"],
        "last_repairs": report.get("repaired", []),
        "events": [
            {
                "component": e.component, "level": e.level, "event": e.event,
                "detail": e.detail, "auto_repaired": e.auto_repaired,
                "created_at": e.created_at.isoformat() if e.created_at else None,
            }
            for e in events
        ],
    }


# ------------------------------------------------------------------ content
content_router = APIRouter(prefix="/api/content", tags=["content"])


@content_router.get("/{slug}")
def content_by_slug(slug: str, db: Session = Depends(get_db)):
    seed_if_empty(db)
    db.commit()
    block = get_block(db, slug)
    if not block:
        from app.core.errors import NotFoundError

        raise NotFoundError("Content")
    return {"slug": block.slug, "kind": block.kind, "title": block.title,
            "body_md": block.body_md, "meta": block.meta_json or {}}


@content_router.get("")
def content_all(db: Session = Depends(get_db)):
    seed_if_empty(db)
    db.commit()
    return {
        "blocks": [
            {"slug": b.slug, "kind": b.kind, "title": b.title}
            for b in all_blocks(db)
        ]
    }


# ------------------------------------------------------------------ public
public_router = APIRouter(tags=["public"])


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    subject: str = Field(default="General", max_length=300)
    message: str = Field(min_length=1, max_length=5000)


@public_router.post("/api/contact")
def contact(body: ContactIn, request: Request, db: Session = Depends(get_db)):
    db.add(
        ContactMessage(
            name=body.name[:200],
            email_enc=encrypt(body.email) or "",
            subject=body.subject[:300],
            body_enc=encrypt(body.message) or "",
        )
    )
    db.commit()
    from app.services.email_service import send_contact_notification

    send_contact_notification(body.name, body.email, body.subject, body.message)
    return {"ok": True, "reply": "Thanks — the team reads every message and typically replies within two business days."}


# ---------------------------------------------------------------- admin
class ContentUpdate(BaseModel):
    title: str | None = None
    body_md: str | None = None
    meta: dict | None = None


admin_router = APIRouter(prefix="/api/admin", tags=["admin"])


@admin_router.put("/content/{slug}")
def update_content(slug: str, body: ContentUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        from app.core.errors import ApiError

        raise ApiError(403, "forbidden", "Admin only")
    block = get_block(db, slug)
    if not block:
        from app.core.errors import NotFoundError

        raise NotFoundError("Content")
    if body.title is not None:
        block.title = body.title[:200]
    if body.body_md is not None:
        block.body_md = body.body_md
    if body.meta is not None:
        block.meta_json = body.meta
    db.commit()
    return {"ok": True, "slug": slug}


@admin_router.get("/usage")
def admin_usage(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import UsageCounter

    _require_admin(user)
    rows = db.query(UsageCounter).order_by(UsageCounter.day.desc()).limit(200).all()
    return {"usage": [{"user_id": r.user_id, "day": r.day, "chats": r.chats, "reports": r.reports} for r in rows]}


@admin_router.post("/eval/run")
async def admin_eval_run(user: User = Depends(get_current_user)):
    """Run the AI quality regression suite now and store the scorecard."""
    from app.services.learning.eval_harness import run_suite

    _require_admin(user)
    return await run_suite()


@admin_router.get("/eval/history")
def admin_eval_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.learning.eval_harness import history as eval_history

    _require_admin(user)
    return eval_history(db)
