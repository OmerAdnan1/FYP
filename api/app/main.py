"""Creates the FastAPI app and registers each feature's routes."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.auth.routes import dev_router as auth_dev_router
from app.auth.routes import router as auth_router
from app.compare.routes import router as compare_router
from app.config import Settings, get_settings
from app.counterparts.routes import router as counterparts_router
from app.documents.routes import router as documents_router
from app.errors import register_error_handlers
from app.export.routes import router as export_router
from app.generation.routes import router as generation_router
from app.health.routes import router as health_router
from app.jobs.routes import router as jobs_router
from app.meetings.routes import router as meetings_router
from app.memory_adapter.routes import router as memory_router
from app.requirements.routes import router as requirements_router
from app.review.routes import router as review_router
from app.suggestions.routes import router as suggestions_router
from app.versions.routes import router as versions_router

# Only used when DEV_LOGIN=true, where anyone can log in as anyone anyway.
_DEV_SESSION_SECRET = "quorum-dev-login-only-not-a-secret"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="Quorum API")
    app.add_middleware(
        SessionMiddleware,
        secret_key=_session_secret(settings),
        session_cookie="quorum_session",
        same_site="lax",
        max_age=8 * 60 * 60,  # one working day
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(documents_router)
    app.include_router(versions_router)
    app.include_router(jobs_router)
    app.include_router(export_router)
    app.include_router(generation_router)
    app.include_router(suggestions_router)
    app.include_router(compare_router)
    app.include_router(requirements_router)
    app.include_router(review_router)
    app.include_router(counterparts_router)
    app.include_router(meetings_router)
    app.include_router(memory_router)
    register_error_handlers(app)
    if settings.dev_login:
        app.include_router(auth_dev_router)
    return app


def _session_secret(settings: Settings) -> str:
    if settings.session_secret:
        return settings.session_secret
    if settings.dev_login:
        return _DEV_SESSION_SECRET
    raise RuntimeError("SESSION_SECRET must be set when DEV_LOGIN is off")


app = create_app()
