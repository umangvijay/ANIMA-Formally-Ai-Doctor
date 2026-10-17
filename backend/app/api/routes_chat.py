"""Chat routes: threads, messages, symptom analysis (JSON + SSE stream)."""
from __future__ import annotations

import asyncio
import json
import re

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user
from app.core.crypto import decrypt, encrypt
from app.core.logging import logger
from app.db.database import get_db
from app.db.models import ChatMessage, ChatThread, User
from app.services.medical import prompts, safety
from app.services import accounts
from app.services.medical.symptom_engine import SymptomResult, analyze, _parse_json_loose
from app.services.providers.base import CallContext
from app.services.providers.router import router as tier_router
from app.services.rag.retriever import retrieve

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    thread_id: str | None = None
    profile: dict = Field(default_factory=dict)
    stream: bool = False


def _get_thread(db: Session, user: User, thread_id: str | None, create: bool = True) -> ChatThread | None:
    if thread_id:
        thread = db.query(ChatThread).filter(ChatThread.id == thread_id, ChatThread.user_id == user.id).first()
        if not thread:
            from app.core.errors import NotFoundError

            raise NotFoundError("Thread")
        return thread
    if not create:
        return None
    thread = ChatThread(user_id=user.id, title="New conversation")
    db.add(thread)
    db.commit()
    db.refresh(thread)
    return thread


def _thread_history(db: Session, thread: ChatThread, limit: int = 24) -> list[dict]:
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.thread_id == thread.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
        .all()
    )
    out = []
    for r in reversed(rows):
        content = decrypt(r.content_enc) or ""
        out.append({"role": r.role, "content": content})
    return out


def _serialize_message(m: ChatMessage) -> dict:
    return {
        "id": m.id,
        "role": m.role,
        "content": decrypt(m.content_enc) or "",
        "meta": m.meta_json or {},
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }


@router.get("/threads")
def list_threads(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    threads = (
        db.query(ChatThread)
        .filter(ChatThread.user_id == user.id)
        .order_by(ChatThread.updated_at.desc())
        .limit(50)
        .all()
    )
    return {"threads": [{"id": t.id, "title": t.title, "updated_at": t.updated_at.isoformat()} for t in threads]}


@router.get("/threads/{thread_id}")
def get_thread(thread_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    thread = _get_thread(db, user, thread_id, create=False)
    assert thread is not None
    msgs = (
        db.query(ChatMessage)
        .filter(ChatMessage.thread_id == thread.id)
        .order_by(ChatMessage.created_at.asc())
        .limit(200)
        .all()
    )
    return {"thread": {"id": thread.id, "title": thread.title}, "messages": [_serialize_message(m) for m in msgs]}


class ThreadRename(BaseModel):
    title: str = Field(min_length=1, max_length=120)


@router.patch("/threads/{thread_id}")
def rename_thread(thread_id: str, body: ThreadRename, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    thread = _get_thread(db, user, thread_id, create=False)
    assert thread is not None
    thread.title = body.title.strip()[:120]
    db.commit()
    return {"ok": True, "title": thread.title}


@router.delete("/threads/{thread_id}")
def delete_thread(thread_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    thread = _get_thread(db, user, thread_id, create=False)
    assert thread is not None
    db.query(ChatMessage).filter(ChatMessage.thread_id == thread.id).delete()
    db.delete(thread)
    db.commit()
    return {"ok": True}


@router.get("/search")
def search_conversations(q: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Full-text search across the user's own decrypted chat history.

    Returns matching snippets with their thread so the sidebar can jump
    straight to the conversation. Bounded to the 500 most recent messages."""
    query = (q or "").strip()[:80]
    if len(query) < 2:
        raise ApiError(422, "bad_query", "Search needs at least 2 characters")
    low = query.lower()
    rows = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(500)
        .all()
    )
    thread_titles = {
        t.id: t.title for t in db.query(ChatThread).filter(ChatThread.user_id == user.id).all()
    }
    hits = []
    for m in rows:
        content = decrypt(m.content_enc) or ""
        idx = content.lower().find(low)
        if idx == -1:
            continue
        hits.append({
            "thread_id": m.thread_id,
            "thread_title": thread_titles.get(m.thread_id, "Conversation"),
            "message_id": m.id,
            "role": m.role,
            "snippet": content[max(0, idx - 40): idx + 120].strip(),
            "created_at": m.created_at.isoformat() if m.created_at else None,
        })
        if len(hits) >= 20:
            break
    return {"query": query, "hits": hits}


# ------------------------------------------------------------------ JSON mode
@router.post("")
async def chat(body: ChatIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # per-plan daily quota (server-side)
    allowed, used, limit = accounts.check_quota(db, user, "chats")
    if not allowed:
        from app.core.errors import ApiError

        raise ApiError(429, "quota_exceeded", f"Daily chat limit reached ({used}/{limit} on the {user.plan} plan). Upgrade or come back tomorrow.")
    thread = _get_thread(db, user, body.thread_id)
    history = _thread_history(db, thread)  # type: ignore[arg-type]
    profile = body.profile or (user.profile_json or {})

    user_msg = ChatMessage(thread_id=thread.id, user_id=user.id, role="user",
                           content_enc=encrypt(body.message) or "", meta_json={})
    db.add(user_msg)
    db.commit()

    result = await analyze(body.message, history=history, profile=profile, user_id=user.id)

    assistant_msg = ChatMessage(
        thread_id=thread.id,
        user_id=user.id,
        role="assistant",
        content_enc=encrypt(result.answer_md) or "",
        meta_json={
            "sections": result.sections,
            "triage": result.triage,
            "evidence": result.evidence[:6],
            "model": result.model,
            "disclaimer": result.disclaimer,
            "emergency": result.emergency,
            "intent": "chat",
            "bandit_features": result.thread_meta.get("bandit_features"),
        },
    )
    db.add(assistant_msg)
    if thread.title == "New conversation":  # type: ignore[union-attr]
        thread.title = (result.sections.get("focus") or body.message)[:60]  # type: ignore[union-attr]
    accounts.bump_usage(db, user.id, "chats")
    db.commit()

    return {
        "thread_id": thread.id,  # type: ignore[union-attr]
        "message": _serialize_message(assistant_msg),
        "sections": result.sections,
        "triage": result.triage,
        "evidence": result.evidence,
        "model": result.model,
        "disclaimer": result.disclaimer,
        "emergency": result.emergency,
    }


# ------------------------------------------------------------------ SSE mode
@router.post("/stream")
async def chat_stream(body: ChatIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """SSE: status events → text deltas → final structured payload."""
    # per-plan daily quota (server-side) — same gate as JSON mode
    allowed, used, limit = accounts.check_quota(db, user, "chats")
    if not allowed:
        from app.core.errors import ApiError

        raise ApiError(429, "quota_exceeded", f"Daily chat limit reached ({used}/{limit} on the {user.plan} plan). Upgrade or come back tomorrow.")

    async def event_stream():
        yield f"data: {json.dumps({'type': 'status', 'stage': 'safety_check'})}\n\n"
        check = safety.safety_precheck(body.message)
        thread = _get_thread(db, user, body.thread_id)
        history = _thread_history(db, thread)  # type: ignore[arg-type]

        if check.is_emergency:
            result = await analyze(body.message, history, {}, user.id)
            yield f"data: {json.dumps({'type': 'delta', 'text': result.answer_md})}\n\n"
            payload = _final_payload(db, user, thread, body, result)  # type: ignore[arg-type]
            yield f"data: {json.dumps({'type': 'final', **payload})}\n\n"
            return

        drug = safety.mentions_drug(body.message)
        yield f"data: {json.dumps({'type': 'status', 'stage': 'retrieving_knowledge'})}\n\n"
        retrieval = await asyncio.to_thread(retrieve, body.message, 10, user.id)

        # Tier 3 (no cloud provider): one analyze() pass, streamed as it is.
        # The old path streamed a context-less local answer and then re-ran
        # analyze() — slow, and it overwrote the good answer with the weak one.
        from app.services.providers.router import router as _router

        cloud_available = (_router.gemini.available() and not _router.gemini.breaker_open()) or (
            _router.hf.available() and not _router.hf.breaker_open()
        )
        if not cloud_available:
            yield f"data: {json.dumps({'type': 'status', 'stage': 'generating'})}\n\n"
            result = await analyze(body.message, history, body.profile or {}, user.id)
            pos = 0
            text = result.answer_md
            for m in re.finditer(r"[.!?\n]+\s*", text):
                if m.end() - pos >= 24:
                    yield f"data: {json.dumps({'type': 'delta', 'text': text[pos:m.end()]})}\n\n"
                    pos = m.end()
            if pos < len(text):
                yield f"data: {json.dumps({'type': 'delta', 'text': text[pos:]})}\n\n"
            payload = _final_payload(db, user, thread, body, result)  # type: ignore[arg-type]
            yield f"data: {json.dumps({'type': 'final', **payload})}\n\n"
            return

        yield f"data: {json.dumps({'type': 'status', 'stage': 'gathering_live_evidence'})}\n\n"
        from app.services.providers.openfda import openfda
        from app.services.providers.web_evidence import web_evidence

        # gather() rejects None tasks — build the list conditionally or live
        # evidence silently dies whenever no drug is mentioned
        tasks = []
        if drug:
            tasks.append(asyncio.to_thread(openfda.summarize_for_context, drug))
        tasks.append(asyncio.to_thread(
            web_evidence.matching_feed_items,
            [drug] if drug else [w for w in body.message.lower().split() if len(w) > 5][:3],
        ))
        fda_text, web_items = "", []
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            if drug:
                fda_text = results[0] if isinstance(results[0], str) else ""
                web_items = results[1] if isinstance(results[1], list) else []
            else:
                web_items = results[0] if isinstance(results[0], list) else []
        except Exception:
            pass

        ctx = CallContext(
            intent="chat", has_drug=bool(drug), json_mode=False, temperature=0.45,
            max_tokens=6144, prompt_chars=len(body.message) + retrieval.total_tokens_approx * 4,
        )
        from app.services.medical.prompts import build_chat_user_prompt

        web_block = "\n".join(f"({ev.source.upper()}) {ev.title} — {ev.summary[:200]} ({ev.url})" for ev in web_items)
        user_prompt = build_chat_user_prompt(
            body.message, retrieval.context_text, web_block,
            "\n".join(f"{'Person' if h['role'] == 'user' else 'Auscula'}: {h['content'][:900]}" for h in history[-24:]),
            fda_text, "",
        )

        yield f"data: {json.dumps({'type': 'status', 'stage': 'generating'})}\n\n"
        from app.services.medical.guardrails import StreamGuard

        stream_guard = StreamGuard(evidence_count=len(retrieval.evidence) + len(web_items))
        used_provider = "unknown"
        try:
            async for provider, delta in _stream_generate(prompts.CHAT_SYSTEM, [{"role": "user", "content": user_prompt}], ctx):
                used_provider = provider
                guarded = stream_guard.feed(delta)
                if guarded:
                    yield f"data: {json.dumps({'type': 'delta', 'text': guarded})}\n\n"
        except Exception as e:
            logger.warning("stream failed: %s", e)
            if not stream_guard.full:
                result = await analyze(body.message, history, body.profile or {}, user.id)
                yield f"data: {json.dumps({'type': 'delta', 'text': result.answer_md})}\n\n"
                payload = _final_payload(db, user, thread, body, result)  # type: ignore[arg-type]
                yield f"data: {json.dumps({'type': 'final', **payload})}\n\n"
                return

        tail = stream_guard.flush()
        if tail:
            yield f"data: {json.dumps({'type': 'delta', 'text': tail})}\n\n"
        full_text = stream_guard.full

        # structured wrap-up: parse or re-analyze for the structured payload
        parsed = _parse_json_loose(full_text)
        if parsed:
            result = SymptomResult(answer_md=full_text, sections=parsed)
        else:
            result = await analyze(body.message, history, body.profile or {}, user.id)
            if not result.answer_md:
                result.answer_md = full_text
        payload = _final_payload(db, user, thread, body, result, override_text=full_text or None)  # type: ignore[arg-type]
        yield f"data: {json.dumps({'type': 'final', **payload})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


async def _stream_generate(system: str, messages: list[dict], ctx: CallContext):
    import threading

    import asyncio as _asyncio

    queue: asyncio.Queue = asyncio.Queue()
    stop = threading.Event()

    async def consume():
        loop = _asyncio.get_running_loop()

        def work():
            try:
                for provider, delta in tier_router.stream(system, messages, ctx):
                    if stop.is_set():
                        break  # client gone — stop pulling from the provider
                    loop.call_soon_threadsafe(queue.put_nowait, (provider, delta))
            except Exception as e:
                if not stop.is_set():
                    loop.call_soon_threadsafe(queue.put_nowait, ("__error__", str(e)))
            finally:
                if not stop.is_set():
                    loop.call_soon_threadsafe(queue.put_nowait, None)

        await _asyncio.to_thread(work)

    task = _asyncio.create_task(consume())
    try:
        while True:
            item = await queue.get()
            if item is None:
                break
            if item[0] == "__error__":
                raise RuntimeError(item[1])
            yield item
    finally:
        stop.set()  # generator closed early (disconnect) — unblock the worker thread
        task.cancel()


def _final_payload(db: Session, user: User, thread: ChatThread, body: ChatIn,
                   result: SymptomResult, override_text: str | None = None) -> dict:
    user_msg = ChatMessage(thread_id=thread.id, user_id=user.id, role="user",
                           content_enc=encrypt(body.message) or "", meta_json={})
    assistant_msg = ChatMessage(
        thread_id=thread.id, user_id=user.id, role="assistant",
        content_enc=encrypt(override_text or result.answer_md) or "",
        meta_json={
            "sections": result.sections, "triage": result.triage, "evidence": result.evidence[:6],
            "model": result.model, "disclaimer": result.disclaimer, "emergency": result.emergency,
            "intent": "chat", "bandit_features": result.thread_meta.get("bandit_features"),
        },
    )
    db.add(user_msg)
    db.add(assistant_msg)
    if thread.title == "New conversation":
        thread.title = (result.sections.get("focus") or body.message)[:60]
    accounts.bump_usage(db, user.id, "chats")
    db.commit()
    return {
        "thread_id": thread.id,
        "message_id": assistant_msg.id,
        "answer_md": override_text or result.answer_md,
        "sections": result.sections,
        "triage": result.triage,
        "evidence": result.evidence,
        "model": result.model,
        "disclaimer": result.disclaimer,
        "emergency": result.emergency,
    }
