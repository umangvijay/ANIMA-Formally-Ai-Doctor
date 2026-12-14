"""Auscula API — FastAPI application factory."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.api import routes_account, routes_auth, routes_chat, routes_demo, routes_enterprise, routes_extra, routes_misc, routes_reports
from app.core.config import get_settings
from app.core.errors import ApiError, RateLimitError, api_error_handler, unhandled_error_handler
from app.core.logging import logger, setup_logging
from app.core.ratelimit import limiter
from app.db.database import init_db
from app.services.learning.self_heal import bootstrap_event


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    init_db()

    s = get_settings()
    if s.sentry_dsn:
        try:
            import sentry_sdk

            sentry_sdk.init(dsn=s.sentry_dsn, traces_sample_rate=0.1, environment=s.environment)
            logger.info("Sentry error tracking enabled")
        except Exception as e:
            logger.warning("Sentry init failed: %s", e)
    # seed dynamic site content
    from app.db.database import session_scope
    from app.services.content.content_service import seed_if_empty

    with session_scope() as db:
        n = seed_if_empty(db)
    if n:
        logger.info("seeded %d content blocks", n)

    # background loops — run on ONE instance only (RUN_BACKGROUND_LOOPS=false on others)
    app.state.background_workers = {}
    if s.run_background_loops:
        from app.services.learning.self_heal import MonitorThread

        monitor = MonitorThread()
        app.state.background_workers["monitor"] = monitor
        monitor.start()
        bootstrap_event()

        from app.services.learning.self_evolve import EvolverThread

        evolver = EvolverThread()
        app.state.background_workers["evolver"] = evolver
        evolver.start()

        from app.services.learning.scheduler import SchedulerThread

        scheduler = SchedulerThread()
        app.state.background_workers["scheduler"] = scheduler
        scheduler.start()
    else:
        logger.info("background loops disabled on this instance (RUN_BACKGROUND_LOOPS=false)")

    # LLM-first: kick off indexing in the background if the index is empty
    from app.services.rag.index_state import index_state
    from app.services.rag.indexer import indexer
    from app.services.rag.store import count

    if count() == 0 and index_state.snapshot()["status"] != "building":
        logger.info("empty index — starting background build")
        indexer.build(background=True)
    try:
        yield
    finally:
        import asyncio

        workers = app.state.background_workers.values()
        for worker in workers:
            worker.stop()
        await asyncio.gather(*(asyncio.to_thread(worker.join, 2) for worker in workers))


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="Auscula API",
        description="Hear what your body is saying — symptom intelligence, any-report analysis, live evidence.",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=3600,
    )
    app.add_middleware(GZipMiddleware, minimum_size=1024)

    # security headers
    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if s.environment == "production":
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
            # strict CSP for the built SPA (dev server needs Vite's eval/inline)
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                "font-src 'self' data: https://fonts.gstatic.com; "
                "img-src 'self' data: blob:; "
                "connect-src 'self'; "
                "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
            )
        return response

    # rate limiting
    @app.middleware("http")
    async def rate_limit(request: Request, call_next):
        path = request.url.path
        if path.startswith("/api/") and request.method in ("POST", "PUT", "PATCH", "DELETE"):
            allowed, remaining, retry = limiter.check(f"rl:{request.client.host if request.client else 'x'}")
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"error": {"code": "rate_limited", "message": f"Too many requests. Retry in {retry}s."}},
                    headers={"Retry-After": str(retry), "X-RateLimit-Limit": str(get_settings().rate_limit_per_minute), "X-RateLimit-Remaining": "0"},
                )
            request.state.remaining = remaining
        response = await call_next(request)
        if path.startswith("/api/"):
            s = get_settings()
            response.headers.setdefault("X-RateLimit-Limit", str(s.rate_limit_per_minute))
            if hasattr(request.state, "remaining"):
                response.headers.setdefault("X-RateLimit-Remaining", str(request.state.remaining))
        return response

    # request id + metrics
    import time as _time
    import uuid

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        rid = uuid.uuid4().hex[:12]
        request.state.request_id = rid
        t0 = _time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        try:
            from app.services.metrics import observe

            observe(request.method, request.url.path, response.status_code, _time.perf_counter() - t0)
        except Exception:
            pass
        return response

    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RateLimitError, api_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)

    app.include_router(routes_auth.router)
    app.include_router(routes_chat.router)
    app.include_router(routes_reports.router)
    app.include_router(routes_misc.router)
    app.include_router(routes_misc.knowledge_router)
    app.include_router(routes_misc.system_router)
    app.include_router(routes_misc.content_router)
    app.include_router(routes_misc.public_router)
    app.include_router(routes_misc.admin_router)
    app.include_router(routes_demo.router)
    app.include_router(routes_enterprise.router)
    app.include_router(routes_account.router)
    app.include_router(routes_extra.router)

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        from app.services.metrics import render

        from fastapi import Response

        return Response(render(), media_type="text/plain; version=0.0.4")

    @app.get("/api/version")
    def version():
        s = get_settings()
        return {"app": "Auscula", "version": s.app_version, "environment": s.environment}

    @app.get("/api/health")
    def health():
        from app.services.rag.store import count

        return {"status": "ok", "app": "Auscula", "index_chunks": count()}

    return app


app = create_app()
