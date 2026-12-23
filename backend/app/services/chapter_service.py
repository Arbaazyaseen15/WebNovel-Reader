"""Service for managing cached chapter retrieval."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import FetchError
from app.database.models import Chapter, Novel
from app.schemas.library import CachedChapterResponse
from app.scrapers.base import ScraperError
from app.scrapers.registry import ScraperRegistry
from app.services.cache_service import ensure_utc, is_cache_fresh, is_chapter_cached


class ResourceNotFoundError(Exception):
    """Raised when a requested novel or chapter does not exist in SQLite."""


def _split_paragraphs(content: str) -> list[str]:
    return [part.strip() for part in content.split("\n\n") if part.strip()]


def _neighbor_chapter_ids(db: Session, chapter: Chapter) -> tuple[int | None, int | None]:
    prev_id = db.execute(
        select(Chapter.id)
        .where(
            Chapter.novel_id == chapter.novel_id,
            Chapter.chapter_number < chapter.chapter_number,
        )
        .order_by(Chapter.chapter_number.desc())
        .limit(1)
    ).scalar_one_or_none()

    next_id = db.execute(
        select(Chapter.id)
        .where(
            Chapter.novel_id == chapter.novel_id,
            Chapter.chapter_number > chapter.chapter_number,
        )
        .order_by(Chapter.chapter_number.asc())
        .limit(1)
    ).scalar_one_or_none()

    return prev_id, next_id


def build_chapter_response(
    db: Session,
    chapter: Chapter,
    *,
    novel_title: str,
    from_cache: bool,
    cache_stale: bool = False,
) -> CachedChapterResponse:
    """Serialize a Chapter ORM row with navigation IDs and plain-text paragraphs."""
    prev_id, next_id = _neighbor_chapter_ids(db, chapter)
    content = chapter.content or ""
    return CachedChapterResponse(
        id=chapter.id,
        novel_id=chapter.novel_id,
        novel_title=novel_title,
        chapter_number=chapter.chapter_number,
        title=chapter.title,
        source_url=chapter.source_url,
        paragraphs=_split_paragraphs(content),
        content=content,
        cached_at=ensure_utc(chapter.cached_at) if chapter.cached_at else None,
        from_cache=from_cache,
        cache_stale=cache_stale,
        prev_chapter_id=prev_id,
        next_chapter_id=next_id,
    )


def get_chapter_with_cache(
    db: Session,
    registry: ScraperRegistry,
    chapter_id: int,
    *,
    ttl_hours: int,
    refresh: bool = False,
) -> CachedChapterResponse:
    """Retrieve a chapter using SQLite cache first, falling back to scraping when needed.

    If cached content is expired and the upstream refresh fails, the expired
    content is preserved and returned with ``cache_stale=True``.
    """
    chapter = db.get(Chapter, chapter_id)
    if chapter is None:
        raise ResourceNotFoundError(f"Chapter {chapter_id} was not found.")

    novel = db.get(Novel, chapter.novel_id)
    if novel is None:
        raise ResourceNotFoundError(f"Novel for chapter {chapter_id} was not found.")

    if not refresh and is_cache_fresh(chapter, ttl_hours):
        return build_chapter_response(
            db,
            chapter,
            novel_title=novel.title,
            from_cache=True,
            cache_stale=False,
        )

    has_existing_cache = is_chapter_cached(chapter)
    try:
        adapter = registry.resolve(chapter.source_url)
        extracted = adapter.extract_chapter_content(chapter.source_url)
    except (FetchError, ScraperError):
        if has_existing_cache and not refresh:
            return build_chapter_response(
                db,
                chapter,
                novel_title=novel.title,
                from_cache=True,
                cache_stale=True,
            )
        raise

    now = datetime.now(timezone.utc)
    chapter.title = extracted.title or chapter.title
    chapter.content = extracted.content
    chapter.cached_at = now
    novel.updated_at = now
    db.commit()
    db.refresh(chapter)

    return build_chapter_response(
        db,
        chapter,
        novel_title=novel.title,
        from_cache=False,
        cache_stale=False,
    )
