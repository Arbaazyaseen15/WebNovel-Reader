"""Cached chapter retrieval API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import FetchError, UnsafeURLError
from app.database.connection import get_db
from app.schemas.library import CachedChapterResponse
from app.scrapers.base import ChapterNotFoundError, ScraperError, UnsupportedSiteError
from app.scrapers.registry import ScraperRegistry
from app.services.chapter_service import ResourceNotFoundError, get_chapter_with_cache

router = APIRouter(prefix="/api/chapters", tags=["chapters"])


@router.get("/{chapter_id}", response_model=CachedChapterResponse)
def get_chapter(
    chapter_id: int,
    request: Request,
    refresh: bool = Query(default=False, description="Bypass fresh cache and re-fetch from source."),
    db: Session = Depends(get_db),
) -> CachedChapterResponse:
    """Return clean chapter text from SQLite cache, scraping only when missing, expired, or refreshed."""
    registry: ScraperRegistry = request.app.state.scraper_registry
    settings: Settings = request.app.state.settings

    try:
        return get_chapter_with_cache(
            db,
            registry,
            chapter_id,
            ttl_hours=settings.cache_ttl_hours,
            refresh=refresh,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except UnsupportedSiteError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ChapterNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScraperError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
