"""Local library API endpoints for saving, viewing, refreshing, and deleting novels."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import FetchError, UnsafeURLError
from app.database.connection import get_db
from app.schemas.library import (
    AddNovelRequest,
    AddNovelResponse,
    NovelDetailResponse,
    NovelSummary,
    RefreshNovelResponse,
)
from app.scrapers.base import ChapterNotFoundError, ScraperError, UnsupportedSiteError
from app.scrapers.registry import ScraperRegistry
from app.services.chapter_service import ResourceNotFoundError
from app.services.novel_service import (
    add_or_open_url,
    delete_novel,
    get_novel_detail,
    list_novels,
    refresh_novel_chapters,
)

router = APIRouter(prefix="/api/novels", tags=["novels"])


def _get_registry(request: Request) -> ScraperRegistry:
    return request.app.state.scraper_registry


def _get_settings(request: Request) -> Settings:
    return request.app.state.settings


@router.get("", response_model=list[NovelSummary])
def get_library(db: Session = Depends(get_db)) -> list[NovelSummary]:
    """Return all saved novels in the local library."""
    return list_novels(db)


@router.post("", response_model=AddNovelResponse, status_code=status.HTTP_201_CREATED)
def add_novel(
    payload: AddNovelRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AddNovelResponse:
    """Add a novel homepage URL or direct chapter URL to the local SQLite library."""
    registry = _get_registry(request)
    settings = _get_settings(request)

    try:
        return add_or_open_url(
            db,
            registry,
            payload.url,
            ttl_hours=settings.cache_ttl_hours,
        )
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


@router.get("/{novel_id}", response_model=NovelDetailResponse)
def get_novel(
    novel_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> NovelDetailResponse:
    """Return metadata and ordered chapter directory for a saved novel."""
    settings = _get_settings(request)
    try:
        return get_novel_detail(db, novel_id, ttl_hours=settings.cache_ttl_hours)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{novel_id}/refresh", response_model=RefreshNovelResponse)
def refresh_novel(
    novel_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> RefreshNovelResponse:
    """Re-fetch chapter listings from source without wiping cached chapter text."""
    registry = _get_registry(request)
    settings = _get_settings(request)
    try:
        return refresh_novel_chapters(
            db,
            registry,
            novel_id,
            ttl_hours=settings.cache_ttl_hours,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except UnsupportedSiteError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ScraperError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.delete("/{novel_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_novel(
    novel_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Delete a novel and its cached chapters and progress from the local library."""
    try:
        delete_novel(db, novel_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
