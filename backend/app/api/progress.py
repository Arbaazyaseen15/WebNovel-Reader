"""Reading progress API endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.progress import ReadingProgressResponse, SaveProgressRequest
from app.services.chapter_service import ResourceNotFoundError
from app.services.progress_service import (
    ProgressValidationError,
    get_novel_progress,
    list_recent_progress,
    save_novel_progress,
)

router = APIRouter(prefix="/api/progress", tags=["progress"])


@router.get("", response_model=list[ReadingProgressResponse])
def get_recent_progress(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[ReadingProgressResponse]:
    """Return recently read novels ordered by last-read timestamp descending."""
    return list_recent_progress(db, limit=limit)


@router.get("/{novel_id}", response_model=ReadingProgressResponse | None)
def get_progress_for_novel(
    novel_id: int,
    db: Session = Depends(get_db),
) -> ReadingProgressResponse | None:
    """Return the saved reading position for a novel, or null if none exists yet."""
    try:
        return get_novel_progress(db, novel_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/{novel_id}", response_model=ReadingProgressResponse)
def upsert_progress_for_novel(
    novel_id: int,
    payload: SaveProgressRequest,
    db: Session = Depends(get_db),
) -> ReadingProgressResponse:
    """Persist the user's current chapter, scroll offset, and completion percentage."""
    try:
        return save_novel_progress(db, novel_id, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ProgressValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
