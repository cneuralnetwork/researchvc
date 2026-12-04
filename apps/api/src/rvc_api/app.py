"""FastAPI application factory."""

from __future__ import annotations

import json
import logging
import sys
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from rvc_core import branding

from . import errors, tasks  # noqa: F401  (registers job handlers)
from .config import get_settings
from .db import Base, SessionLocal, engine
from .security import limiter


class JsonFormatter(logging.Formatter):
    def format(self, r: logging.LogRecord) -> str:
        d = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(r.created)), "level": r.levelname,
             "logger": r.name, "msg": r.getMessage()}
        for k in ("request_id", "method", "path", "status", "ms", "user"):
            if hasattr(r, k):
                d[k] = getattr(r, k)
        if r.exc_info:
            d["exc"] = self.formatException(r.exc_info)
        return json.dumps(d)


def configure_logging() -> None:
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(JsonFormatter())
    root = logging.getLogger("rvc")
    root.handlers = [h]
    root.setLevel(logging.INFO)
    root.propagate = False


def create_app(create_tables: bool | None = None) -> FastAPI:
    s = get_settings()
    problems = s.validate_for_production()
    if problems:
        raise RuntimeError("invalid production configuration: " + "; ".join(problems))
    configure_logging()
    log = logging.getLogger("rvc.http")
    if s.sentry_dsn:
        try:
            import sentry_sdk  # type: ignore[import-not-found]

            sentry_sdk.init(dsn=s.sentry_dsn, send_default_pii=False)
        except ImportError:
            log.warning("RVC_SENTRY_DSN set but sentry-sdk is not installed")
    if s.storage_backend == "s3":
        from .storage import reset_s3_client, s3_client

        reset_s3_client()
        s3_client()  # create in the main thread; shared by request threads
    if create_tables or (create_tables is None and s.database_url.startswith("sqlite")):
        Base.metadata.create_all(engine())

    app = FastAPI(title=f"{branding.PRODUCT_NAME} API", version="0.1.0", openapi_url="/api/v1/openapi.json",
                  docs_url="/api/v1/docs", redoc_url=None,
                  description="Versioned REST API for research repositories. All endpoints require authentication "
                              "except /health, /ready, /auth/register, /auth/login and signed blob downloads.")
    errors.install(app)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Request-ID"])

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        if not (rid.isalnum() and len(rid) <= 64):
            rid = uuid.uuid4().hex[:16]
        request.state.request_id = rid
        t0 = time.monotonic()
        ip = request.client.host if request.client else "?"
        if request.url.path.startswith("/api/v1/") and not request.url.path.startswith("/api/v1/blobs/"):
            who = request.headers.get("authorization", "")[-16:] or request.cookies.get("rvc_session", "")[-16:] or ip
            if not limiter().hit(f"api:{who}", s.rate_limit_per_minute):
                return JSONResponse({"error": "rate_limited", "message": "too many requests", "request_id": rid},
                                    status_code=429, headers={"Retry-After": "60", "X-Request-ID": rid})
        try:
            resp = await call_next(request)
        except Exception:
            log.exception("unhandled error", extra={"request_id": rid, "path": request.url.path})
            resp = JSONResponse({"error": "internal", "message": "internal server error", "request_id": rid},
                                status_code=500)
        resp.headers["X-Request-ID"] = rid
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["X-Frame-Options"] = "DENY"
        log.info("request", extra={"request_id": rid, "method": request.method, "path": request.url.path,
                                   "status": resp.status_code, "ms": round((time.monotonic() - t0) * 1000, 1)})
        return resp

    from .routers import accounts, integrations, mutations, research, sync

    prefix = "/api/v1"
    app.include_router(accounts.router, prefix=prefix)
    app.include_router(sync.router, prefix=prefix)
    app.include_router(sync.blob_router, prefix=prefix)
    app.include_router(research.router, prefix=prefix)
    app.include_router(mutations.router, prefix=prefix)
    app.include_router(integrations.router, prefix=prefix)

    @app.get("/health", tags=["ops"])
    def health():
        return {"status": "ok"}

    @app.get("/ready", tags=["ops"])
    def ready():
        checks = {}
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception as e:  # noqa: BLE001
            checks["database"] = f"error: {type(e).__name__}"
        from pathlib import Path

        p = Path(s.storage_path)
        try:
            p.mkdir(parents=True, exist_ok=True)
            (p / ".ready").write_text("ok")
            checks["storage"] = "ok"
        except OSError as e:
            checks["storage"] = f"error: {e.strerror}"
        ok = all(v == "ok" for v in checks.values())
        return JSONResponse({"status": "ready" if ok else "not_ready", "checks": checks}, status_code=200 if ok else 503)

    return app
