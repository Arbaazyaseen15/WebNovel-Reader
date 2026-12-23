"""Service for managing the local novel library and chapter directories."""

from datetime import datetime, timezone

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.security import FetchError
from app.database.models import Chapter, Novel
from app.schemas.library import (
    AddNovelResponse,
    ChapterListItem,
    NovelDetailResponse,
    NovelSummary,
    RefreshNovelResponse,
)
from app.schemas.scrape import ChapterSummary, NovelMetadata
from app.scrapers.base import ScraperError
from app.scrapers.registry import ScraperRegistry
from app.services.cache_service import ensure_utc, is_cache_expired, is_chapter_cached
from app.services.chapter_service import ResourceNotFoundError, build_chapter_response


def _to_novel_summary(db: Session, novel: Novel) -> NovelSummary:
    chapter_count = db.execute(
        select(func.count(Chapter.id)).where(Chapter.novel_id == novel.id)
    ).scalar_one()
    cached_count = db.execute(
        select(func.count(Chapter.id)).where(
            Chapter.novel_id == novel.id,
            Chapter.content.is_not(None),
            Chapter.content != "",
        )
    ).scalar_one()
    return NovelSummary(
        id=novel.id,
        title=novel.title,
        author=novel.author,
        description=novel.description,
        cover_url=novel.cover_url,
        source_url=novel.source_url,
        chapter_count=int(chapter_count),
        cached_count=int(cached_count),
        created_at=ensure_utc(novel.created_at),
        updated_at=ensure_utc(novel.updated_at),
    )


def _to_chapter_list_item(chapter: Chapter, ttl_hours: int) -> ChapterListItem:
    return ChapterListItem(
        id=chapter.id,
        novel_id=chapter.novel_id,
        chapter_number=chapter.chapter_number,
        title=chapter.title,
        source_url=chapter.source_url,
        is_cached=is_chapter_cached(chapter),
        cached_at=ensure_utc(chapter.cached_at) if chapter.cached_at else None,
        is_cache_expired=is_cache_expired(chapter, ttl_hours),
    )


def _get_ordered_chapters(db: Session, novel_id: int) -> list[Chapter]:
    return list(
        db.execute(
            select(Chapter)
            .where(Chapter.novel_id == novel_id)
            .order_by(Chapter.chapter_number.asc(), Chapter.id.asc())
        )
        .scalars()
        .all()
    )


def _upsert_novel(db: Session, metadata: NovelMetadata) -> Novel:
    existing = db.execute(
        select(Novel).where(Novel.source_url == metadata.source_url)
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if existing is not None:
        existing.title = metadata.title
        existing.author = metadata.author
        existing.description = metadata.description
        existing.cover_url = metadata.cover_url
        existing.updated_at = now
        db.flush()
        return existing

    novel = Novel(
        title=metadata.title,
        author=metadata.author,
        description=metadata.description,
        cover_url=metadata.cover_url,
        source_url=metadata.source_url,
        created_at=now,
        updated_at=now,
    )
    db.add(novel)
    db.flush()
    return novel


def _upsert_chapters(
    db: Session,
    novel: Novel,
    summaries: list[ChapterSummary],
) -> int:
    """Insert new chapters and update ordering/titles without wiping cached text."""
    existing_rows = _get_ordered_chapters(db, novel.id)
    by_url = {ch.source_url: ch for ch in existing_rows}
    added_count = 0

    for summary in summaries:
        existing = by_url.get(summary.source_url)
        if existing is not None:
            existing.title = summary.title
            existing.chapter_number = summary.chapter_number
        else:
            chapter = Chapter(
                novel_id=novel.id,
                title=summary.title,
                source_url=summary.source_url,
                chapter_number=summary.chapter_number,
            )
            db.add(chapter)
            by_url[summary.source_url] = chapter
            added_count += 1

    db.flush()
    return added_count


def list_novels(db: Session) -> list[NovelSummary]:
    """Return all saved novels with aggregated chapter/cache counts in a single query."""
    is_cached_expr = case(
        (Chapter.content.is_not(None) & (Chapter.content != ""), 1),
        else_=0,
    )
    rows = db.execute(
        select(
            Novel,
            func.count(Chapter.id).label("chapter_count"),
            func.coalesce(func.sum(is_cached_expr), 0).label("cached_count"),
        )
        .outerjoin(Chapter, Chapter.novel_id == Novel.id)
        .group_by(Novel.id)
        .order_by(Novel.updated_at.desc(), Novel.id.desc())
    ).all()

    return [
        NovelSummary(
            id=novel.id,
            title=novel.title,
            author=novel.author,
            description=novel.description,
            cover_url=novel.cover_url,
            source_url=novel.source_url,
            chapter_count=int(chapter_count or 0),
            cached_count=int(cached_count or 0),
            created_at=ensure_utc(novel.created_at),
            updated_at=ensure_utc(novel.updated_at),
        )
        for novel, chapter_count, cached_count in rows
    ]


def get_novel_detail(db: Session, novel_id: int, *, ttl_hours: int) -> NovelDetailResponse:
    """Return a saved novel and its ordered chapter directory."""
    novel = db.get(Novel, novel_id)
    if novel is None:
        raise ResourceNotFoundError(f"Novel {novel_id} was not found.")

    chapters = _get_ordered_chapters(db, novel.id)
    return NovelDetailResponse(
        novel=_to_novel_summary(db, novel),
        chapters=[_to_chapter_list_item(ch, ttl_hours) for ch in chapters],
    )


def add_or_open_url(
    db: Session,
    registry: ScraperRegistry,
    url: str,
    *,
    ttl_hours: int,
) -> AddNovelResponse:
    """Handle adding a novel homepage URL or direct chapter URL to the SQLite library."""
    cleaned_url = url.strip()
    adapter = registry.resolve(cleaned_url)

    if adapter.is_chapter_url(cleaned_url):
        extracted = adapter.extract_chapter_content(cleaned_url)
        novel_url = extracted.novel_source_url or cleaned_url

        metadata: NovelMetadata
        try:
            metadata = adapter.extract_novel_metadata(novel_url)
        except (FetchError, ScraperError):
            metadata = NovelMetadata(
                title=extracted.novel_title or extracted.title,
                source_url=novel_url,
                site=adapter.site_name,
            )

        novel = _upsert_novel(db, metadata)
        now = datetime.now(timezone.utc)

        chapter = db.execute(
            select(Chapter).where(Chapter.source_url == extracted.source_url)
        ).scalar_one_or_none()
        if chapter is None:
            chapter = Chapter(
                novel_id=novel.id,
                title=extracted.title,
                source_url=extracted.source_url,
                chapter_number=extracted.chapter_number or 1,
                content=extracted.content,
                cached_at=now,
            )
            db.add(chapter)
        else:
            chapter.title = extracted.title
            chapter.chapter_number = extracted.chapter_number or chapter.chapter_number
            chapter.content = extracted.content
            chapter.cached_at = now

        novel.updated_at = now
        db.commit()
        db.refresh(novel)
        db.refresh(chapter)

        chapters = _get_ordered_chapters(db, novel.id)
        return AddNovelResponse(
            url_type="chapter",
            novel=_to_novel_summary(db, novel),
            chapters=[_to_chapter_list_item(ch, ttl_hours) for ch in chapters],
            chapter=build_chapter_response(
                db,
                chapter,
                novel_title=novel.title,
                from_cache=False,
                cache_stale=False,
            ),
        )

    metadata = adapter.extract_novel_metadata(cleaned_url)
    chapter_summaries = adapter.extract_chapter_list(cleaned_url)

    novel = _upsert_novel(db, metadata)
    _upsert_chapters(db, novel, chapter_summaries)
    novel.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(novel)

    chapters = _get_ordered_chapters(db, novel.id)
    return AddNovelResponse(
        url_type="novel",
        novel=_to_novel_summary(db, novel),
        chapters=[_to_chapter_list_item(ch, ttl_hours) for ch in chapters],
    )


def refresh_novel_chapters(
    db: Session,
    registry: ScraperRegistry,
    novel_id: int,
    *,
    ttl_hours: int,
) -> RefreshNovelResponse:
    """Re-fetch a saved novel's chapter directory without discarding cached chapter text."""
    novel = db.get(Novel, novel_id)
    if novel is None:
        raise ResourceNotFoundError(f"Novel {novel_id} was not found.")

    adapter = registry.resolve(novel.source_url)
    summaries = adapter.extract_chapter_list(novel.source_url)
    added_count = _upsert_chapters(db, novel, summaries)
    novel.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(novel)

    chapters = _get_ordered_chapters(db, novel.id)
    return RefreshNovelResponse(
        novel=_to_novel_summary(db, novel),
        added_count=added_count,
        total_chapters=len(chapters),
        chapters=[_to_chapter_list_item(ch, ttl_hours) for ch in chapters],
    )


def delete_novel(db: Session, novel_id: int) -> None:
    """Delete a saved novel and cascade-remove its chapters and reading progress."""
    novel = db.get(Novel, novel_id)
    if novel is None:
        raise ResourceNotFoundError(f"Novel {novel_id} was not found.")
    db.delete(novel)
    db.commit()
