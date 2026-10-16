"""Stripe billing — checkout, webhook verification, plan management.

Uses the Stripe REST API directly over httpx (no SDK dependency). Every
feature is dormant until STRIPE_SECRET_KEY is set; the rest of the app treats
billing as "not configured" and keeps serving the free plan.

Webhook signature verification is implemented per Stripe's scheme:
    signed_payload = f"{timestamp}.{raw_body}"
    expected = HMAC-SHA256(webhook_secret, signed_payload)  → compare to v1
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import logger
from app.db.models import User
from app.services.kv import plan_limits, set_setting

API = "https://api.stripe.com/v1"


def configured() -> bool:
    return bool(get_settings().stripe_secret_key)


def plans(db: Session) -> list[dict]:
    """Public plan catalog — quotas come from the DB, prices from Stripe."""
    s = get_settings()
    limits = plan_limits(db)
    catalog = [
        {"plan": "free", "name": "Sprout", "price_id": "", "amount": 0},
        {"plan": "bloom", "name": "Bloom", "price_id": s.stripe_price_bloom, "amount": 999},
        {"plan": "canopy", "name": "Canopy", "price_id": s.stripe_price_canopy, "amount": 2999},
    ]
    for p in catalog:
        p["chats"] = limits.get(p["plan"], limits["free"])[0]
        p["reports"] = limits.get(p["plan"], limits["free"])[1]
        p["checkout"] = configured() and bool(p["price_id"])
    return catalog


async def create_checkout(user: User, plan: str, db: Session) -> dict:
    """Create a Stripe Checkout session for the plan; returns {url}."""
    s = get_settings()
    if not configured():
        return {"ok": False, "error": "billing_not_configured"}
    price_id = {"bloom": s.stripe_price_bloom, "canopy": s.stripe_price_canopy}.get(plan, "")
    if not price_id:
        return {"ok": False, "error": "unknown_plan"}
    frontend = s.oidc_redirect_base or s.frontend_url
    form = {
        "mode": "subscription",
        "success_url": f"{frontend}/app/settings?upgraded={plan}",
        "cancel_url": f"{frontend}/pricing",
        "customer_email": _user_email(user),
        "line_items[0][price]": price_id,
        "line_items[0][quantity]": "1",
        "client_reference_id": user.id,
        "metadata[user_id]": user.id,
        "metadata[plan]": plan,
    }
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.post(
            f"{API}/checkout/sessions",
            data=form,
            headers={"Authorization": f"Bearer {s.stripe_secret_key}"},
        )
    if resp.status_code != 200:
        logger.warning("stripe checkout failed: %s", resp.text[:200])
        return {"ok": False, "error": "stripe_error"}
    return {"ok": True, "url": resp.json().get("url")}


def verify_webhook(raw_body: bytes, signature_header: str) -> dict | None:
    """Verify Stripe's signature header and return the event, or None."""
    secret = get_settings().stripe_webhook_secret
    if not secret or not signature_header:
        return None
    parts = dict(p.split("=", 1) for p in signature_header.split(",") if "=" in p)
    ts, v1 = parts.get("t"), parts.get("v1")
    if not ts or not v1:
        return None
    if abs(time.time() - int(ts)) > 300:  # replay window: 5 min
        return None
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + raw_body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, v1):
        return None
    try:
        return json.loads(raw_body)
    except json.JSONDecodeError:
        return None


def apply_subscription_event(db: Session, event: dict) -> dict:
    """Keep user.plan in sync with checkout sessions and subscription changes."""
    etype = event.get("type", "")
    obj = (event.get("data") or {}).get("object") or {}
    user_id = obj.get("client_reference_id") or (obj.get("metadata") or {}).get("user_id")
    plan = (obj.get("metadata") or {}).get("plan")
    if not user_id:
        # subscription lifecycle events carry the id via metadata only if we set it
        user_id = (obj.get("metadata") or {}).get("user_id")
    if etype == "checkout.session.completed" and user_id and plan:
        _set_plan(db, user_id, plan)
        return {"ok": True, "user_id": user_id, "plan": plan}
    if etype in ("customer.subscription.deleted",) and user_id:
        _set_plan(db, user_id, "free")
        return {"ok": True, "user_id": user_id, "plan": "free"}
    return {"ok": True, "ignored": etype or "unknown"}


def _set_plan(db: Session, user_id: str, plan: str) -> None:
    limits = plan_limits(db)
    if plan not in limits:
        plan = "free"
    user = db.query(User).filter(User.id == user_id).first()
    if user:
        user.plan = plan
        db.add(user)
        logger.info("billing: user %s → plan %s", user_id[:8], plan)


def _user_email(user: User) -> str:
    from app.core.crypto import decrypt

    return decrypt(user.email) or ""
