"""Enterprise routes: billing (Stripe), SSO (OIDC), admin governance
(audit export, runtime settings, training pipeline, retrieval tuner)."""
from __future__ import annotations

import base64
import json

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.crypto import hmac_lookup
from app.core.errors import ApiError
from app.core.security import create_access_token, create_refresh_token, hash_token
from app.db.database import get_db
from app.db.models import AuditLog, RefreshToken, User
from app.services import billing

router = APIRouter(tags=["enterprise"])


# ---------------------------------------------------------------- billing
@router.get("/api/billing/plans")
def billing_plans(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.billing import plans

    return {"plans": plans(db), "current": user.plan, "configured": billing.configured()}


class CheckoutIn(BaseModel):
    plan: str


@router.post("/api/billing/checkout")
async def billing_checkout(body: CheckoutIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.billing import create_checkout

    result = await create_checkout(user, body.plan, db)
    if not result.get("ok"):
        raise ApiError(400, result.get("error", "billing_error"), result.get("error", "Billing error"))
    return result


@router.post("/api/billing/webhook")
async def billing_webhook(request: Request, db: Session = Depends(get_db)):
    """Stripe webhook — signature-verified, updates user plans."""
    from app.services.billing import apply_subscription_event, verify_webhook

    raw = await request.body()
    event = verify_webhook(raw, request.headers.get("stripe-signature", ""))
    if event is None:
        raise ApiError(400, "invalid_signature", "Webhook signature verification failed")
    result = apply_subscription_event(db, event)
    db.commit()
    return result


# ---------------------------------------------------------------- SSO (OIDC)
@router.get("/api/auth/oidc/login")
async def oidc_login(db: Session = Depends(get_db)):
    from app.services.oidc import login_url

    result = await login_url(db)
    db.commit()
    if not result.get("ok"):
        raise ApiError(400, result.get("error", "oidc_error"), "SSO is not configured")
    return result


@router.get("/api/auth/oidc/callback")
async def oidc_callback(code: str, state: str, db: Session = Depends(get_db)):
    """Exchange the code, find-or-create the user, redirect to the SPA with a
    token pair in the URL fragment (fragments are never sent to servers)."""
    from app.services.oidc import exchange_code

    result = await exchange_code(db, code, state)
    db.commit()
    frontend = get_settings().oidc_redirect_base or get_settings().frontend_url
    if not result.get("ok"):
        from urllib.parse import quote

        return Response(status_code=302, headers={
            "Location": f"{frontend}/signin#oidc_error={quote(result.get('error', 'failed'))}",
        })
    email = (result.get("email") or "").lower()
    if not email:
        return Response(status_code=302, headers={"Location": f"{frontend}/signin#oidc_error=no_email"})
    user = db.query(User).filter(User.email_hmac == hmac_lookup(email)).first()
    if not user:
        from app.core.crypto import encrypt

        user = User(email=encrypt(email) or "", email_hmac=hmac_lookup(email),
                    full_name=(result.get("name") or email.split("@")[0])[:200], email_verified=True)
        db.add(user)
        db.commit()
        db.refresh(user)
        db.add(AuditLog(user_id=user.id, action="sso_signup", ip="", detail="oidc"))
    if not user.is_active:
        return Response(status_code=302, headers={"Location": f"{frontend}/signin#oidc_error=disabled"})
    db.add(AuditLog(user_id=user.id, action="sso_login", ip="", detail="oidc"))
    access, _ = create_access_token(user.id, user.role)
    refresh, exp, refresh_hash = create_refresh_token(user.id)
    db.add(RefreshToken(user_id=user.id, token_hash=refresh_hash, expires_at=exp))
    db.commit()
    payload = base64.urlsafe_b64encode(json.dumps({
        "access_token": access, "refresh_token": refresh,
        "user": {"id": user.id, "email": email, "full_name": user.full_name,
                 "plan": user.plan, "role": user.role, "email_verified": True},
    }).encode()).decode()
    return Response(status_code=302, headers={"Location": f"{frontend}/signin#oidc={payload}"})


# ---------------------------------------------------------------- admin governance
def _require_admin(user: User) -> None:
    if user.role != "admin":
        raise ApiError(403, "forbidden", "Admin only")


@router.get("/api/admin/audit/export")
def audit_export(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """SOC2-style CSV export: audit log + health events + eval trend."""
    from app.db.models import EvalRun, HealthEvent

    _require_admin(user)
    lines = ["section,ts,actor_or_component,action_or_event,detail,meta"]

    for a in db.query(AuditLog).order_by(AuditLog.created_at).limit(5000).all():
        lines.append(f"audit,{a.created_at.isoformat() if a.created_at else ''},{a.user_id or ''},{a.action},{a.detail or ''},ip={a.ip or ''}")
    for h in db.query(HealthEvent).order_by(HealthEvent.created_at).limit(2000).all():
        lines.append(f"health,{h.created_at.isoformat() if h.created_at else ''},{h.component},{h.event},{(h.detail or '')[:200]},level={h.level};repaired={h.auto_repaired}")
    for e in db.query(EvalRun).order_by(EvalRun.created_at).limit(500).all():
        lines.append(f"eval,{e.created_at.isoformat() if e.created_at else ''},suite={e.suite},avg_score={e.avg_score},cases={e.cases},tier={e.tier}")
    csv = "\n".join(lines) + "\n"
    return PlainTextResponse(
        csv,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=auscula-audit-export.csv"},
    )


@router.get("/api/admin/settings")
def admin_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.kv import plan_limits, retrieval_params

    _require_admin(user)
    return {"plan_limits": plan_limits(db), "retrieval_params": retrieval_params(db)}


class SettingsIn(BaseModel):
    plan_limits: dict | None = None
    retrieval_params: dict | None = None


@router.put("/api/admin/settings")
def admin_update_settings(body: SettingsIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.kv import DEFAULT_PLAN_LIMITS, DEFAULT_RETRIEVAL, set_setting

    _require_admin(user)
    if body.plan_limits is not None:
        merged = {**DEFAULT_PLAN_LIMITS, **body.plan_limits}
        set_setting(db, "plan_limits", merged)
    if body.retrieval_params is not None:
        from app.services.learning.retrieval_tuner import apply_to_retriever

        merged = {**DEFAULT_RETRIEVAL, **body.retrieval_params}
        set_setting(db, "retrieval_params", merged)
        apply_to_retriever(merged)
    db.commit()
    return {"ok": True}


@router.post("/api/admin/train")
async def admin_train(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Run the DPO→LoRA self-training pipeline (dry-run prepares dataset + script)."""
    from app.services.learning.trainer import run_pipeline

    _require_admin(user)
    body_is_dry = True
    return await run_pipeline(db, dry_run=body_is_dry)


@router.post("/api/admin/tune")
async def admin_tune(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Re-fit retrieval parameters against the golden eval set."""
    from app.services.learning.retrieval_tuner import tune

    _require_admin(user)
    result = await tune(db, quick=True)
    db.commit()
    return result


@router.get("/api/admin/training")
def admin_training_history(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.db.models import TrainingRun

    _require_admin(user)
    rows = db.query(TrainingRun).order_by(TrainingRun.created_at.desc()).limit(20).all()
    return {"runs": [
        {"id": r.id, "base_model": r.base_model, "pairs": r.pairs, "status": r.status,
         "eval_before": r.eval_before, "eval_after": r.eval_after,
         "created_at": r.created_at.isoformat() if r.created_at else None}
        for r in rows
    ]}
