"""FastAPI application entry point for WebNovel Reader."""

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import Engine

from app.api.chapters import router as chapters_router
from app.api.health import router as health_router
from app.api.novels import router as novels_router
from app.api.progress import router as progress_router
from app.api.scrape import router as scrape_router
from app.core.config import Settings, get_settings
from app.database.connection import create_db_engine, create_session_factory, init_db
from app.scrapers.registry import ScraperRegistry, build_default_registry

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    scraper_registry: ScraperRegistry | None = None,
    db_engine: Engine | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    resolved_registry = scraper_registry or build_default_registry(resolved_settings)
    resolved_engine = db_engine or create_db_engine(resolved_settings.database_url)
    init_db(resolved_engine)
    session_factory = create_session_factory(resolved_engine)

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        docs_url="/api/docs"
        if resolved_settings.debug or resolved_settings.environment == "development"
        else None,
        redoc_url=None,
    )
    app.state.settings = resolved_settings
    app.state.scraper_registry = resolved_registry
    app.state.db_engine = resolved_engine
    app.state.session_factory = session_factory

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error for %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={"detail": "An unexpected internal error occurred."},
        )

    app.include_router(health_router)
    app.include_router(scrape_router)
    app.include_router(novels_router)
    app.include_router(chapters_router)
    app.include_router(progress_router)
    return app


app = create_app()
