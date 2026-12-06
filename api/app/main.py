"""Creates the FastAPI app and registers each feature's routes."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.health.routes import router as health_router


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Quorum API")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.web_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health_router)
    return app


app = create_app()
