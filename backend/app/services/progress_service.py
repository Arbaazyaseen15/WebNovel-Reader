"""Service layer for SQLite-backed reading progress management."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Chapter, Novel, ReadingProgress
from app.schemas.progress import ReadingProgressResponse, SaveProgressRequest
from app.services.cache_service import ensure_utc
from app.services.chapter_service import ResourceNotFoundError


class ProgressValidationError(Exception):
    """Raised when a reading progress update references mismatched entities."""


def _serialize(progress: ReadingProgress, novel: Novel, chapter: Chapter) -> ReadingProgressResponse:
    return ReadingProgressResponse(
        novel_id=novel.id,
        novel_title=novel.title,
        novel_author=novel.author,
        novel_cover_url=novel.cover_url,
        chapter_id=chapter.id,
        chapter_number=chapter.chapter_number,
        chapter_title=chapter.title,
        scroll_offset=round(float(progress.scroll_offset), 2),
        completion_percentage=round(float(progress.completion_percentage), 2),
        updated_at=ensure_utc(progress.updated_at),
    )


def list_recent_progress(db: Session, *, limit: int = 10) -> list[ReadingProgressResponse]:
    """Return recently read novels ordered by most recent update first."""
    rows = db.execute(
        select(ReadingProgress, Novel, Chapter)
        .join(Novel, ReadingProgress.novel_id == Novel.id)
        .join(Chapter, ReadingProgress.chapter_id == Chapter.id)
        .order_by(ReadingProgress.updated_at.desc(), ReadingProgress.id.desc())
        .limit(limit)
    ).all()
    return [_serialize(progress, novel, chapter) for progress, novel, chapter in rows]


def get_novel_progress(db: Session, novel_id: int) -> ReadingProgressResponse | None:
    """Return the saved reading progress for a novel, or None if never read."""
    novel = db.get(Novel, novel_id)
    if novel is None:
        raise ResourceNotFoundError(f"Novel {novel_id} was not found.")

    progress = db.execute(
        select(ReadingProgress).where(ReadingProgress.novel_id == novel_id)
    ).scalar_one_or_none()
    if progress is None:
        return None

    chapter = db.get(Chapter, progress.chapter_id)
    if chapter is None:
        return None

    return _serialize(progress, novel, chapter)


def save_novel_progress(
    db: Session,
    novel_id: int,
    payload: SaveProgressRequest,
) -> ReadingProgressResponse:
    """Insert or update reading progress for a novel in SQLite."""
    novel = db.get(Novel, novel_id)
    if novel is None:
        raise ResourceNotFoundError(f"Novel {novel_id} was not found.")

    chapter = db.get(Chapter, payload.chapter_id)
    if chapter is None:
        raise ResourceNotFoundError(f"Chapter {payload.chapter_id} was not found.")

    if chapter.novel_id != novel.id:
        raise ProgressValidationError(
            f"Chapter {chapter.id} does not belong to novel {novel.id}."
        )

    now = datetime.now(timezone.utc)
    progress = db.execute(
        select(ReadingProgress).where(ReadingProgress.novel_id == novel.id)
    ).scalar_one_or_none()

    if progress is None:
        progress = ReadingProgress(
            novel_id=novel.id,
            chapter_id=chapter.id,
            scroll_offset=payload.scroll_offset,
            completion_percentage=payload.completion_percentage,
            updated_at=now,
        )
        db.add(progress)
    else:
        progress.chapter_id = chapter.id
        progress.scroll_offset = payload.scroll_offset
        progress.completion_percentage = payload.completion_percentage
        progress.updated_at = now

    novel.updated_at = now
    db.commit()
    db.refresh(progress)
    return _serialize(progress, novel, chapter)
