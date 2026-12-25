"""FrostCare API application."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from . import migrate
from .config import settings
from .routers import (
    appointments,
    auth,
    caregivers,
    clinicians,
    instructions,
    notifications,
    patients,
    symptoms,
    sync,
    tasks,
)

logger = logging.getLogger("frostcare")

FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
DOCS_ASSETS = Path(__file__).resolve().parent / "static" / "swagger"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "img-src 'self' data: blob:; "
        "style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    ),
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not settings.testing:
        try:
            migrate.upgrade()
        except Exception as exc:  # pragma: no cover - startup diagnostics
            logger.error("Database migration failed: %s", exc)
            raise
        if settings.seed_demo_data:
            from .seed import ensure_demo_data

            ensure_demo_data()
    yield


app = FastAPI(
    title="FrostCare API",
    description=(
        "Winter-aware oncology patient support platform. FrostCare supports coordination "
        "and understanding of care instructions. It does not diagnose, treat, or replace "
        "the care team."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    if settings.cookie_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_request: Request, exc: IntegrityError):  # pragma: no cover - defensive
    logger.warning("Integrity error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": "That change conflicts with an existing record."},
    )


@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Some of the information sent was not valid.", "errors": exc.errors()},
    )


for module in (auth, patients, symptoms, appointments, tasks, instructions, caregivers, clinicians, notifications, sync):
    app.include_router(module.router)


if DOCS_ASSETS.exists():  # pragma: no cover - static assets shipped with the app
    from fastapi.staticfiles import StaticFiles

    app.mount("/api/docs-assets", StaticFiles(directory=str(DOCS_ASSETS)), name="docs-assets")

    @app.get("/api/docs", include_in_schema=False)
    def api_docs():
        """Swagger UI served from local assets with an external bootstrap script.

        The app's CSP forbids inline scripts, so the bundle and its init file are
        served from /api/docs-assets and loaded with plain script tags.
        """
        from fastapi.responses import HTMLResponse

        return HTMLResponse(
            """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>FrostCare API</title>
  <link rel="icon" href="/api/docs-assets/favicon-32x32.png" />
  <link rel="stylesheet" href="/api/docs-assets/swagger-ui.css" />
  <style>body { margin: 0; background: #fbfcfd; } .topbar { display: none; }</style>
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="/api/docs-assets/swagger-ui-bundle.js"></script>
  <script src="/api/docs-assets/swagger-init.js"></script>
</body>
</html>"""
        )


@app.get("/api/health", tags=["system"])
def health() -> dict:
    from .ai.service import provider_info

    return {
        "status": "ok",
        "app": settings.app_name,
        "version": "1.0.0",
        "environment": settings.environment,
        "ai": provider_info(),
        "weather_provider": settings.weather_provider,
    }


@app.get("/api/disclaimer", tags=["system"])
def disclaimer() -> dict:
    return {
        "short": (
            "FrostCare is a coordination and comprehension tool. It does not diagnose, "
            "prescribe, monitor emergencies, or replace your care team."
        ),
        "emergency": "For an emergency, contact your local emergency number, not this app.",
    }


if FRONTEND_DIST.exists():  # pragma: no cover - only when a production build exists
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        """Serve the built single-page app, with index.html as the client-side fallback."""
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found.")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
