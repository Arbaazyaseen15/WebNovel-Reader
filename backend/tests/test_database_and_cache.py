"""Unit tests for SQLite models, constraints, caching, and library services."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.security import FetchError, SafeHttpFetcher
from app.database.connection import create_db_engine, create_session_factory, init_db
from app.database.models import Chapter, Novel, ReadingProgress
from app.schemas.scrape import ChapterContent, ChapterSummary, NovelMetadata
from app.scrapers.base import BaseScraperAdapter
from app.scrapers.registry import ScraperRegistry
from app.services.cache_service import is_cache_expired, is_cache_fresh
from app.services.chapter_service import get_chapter_with_cache
from app.services.novel_service import add_or_open_url, delete_novel, refresh_novel_chapters


class CountingAdapter(BaseScraperAdapter):
    """Fake adapter counting outbound calls to verify cache-first behavior."""

    site_name = "gutenberg"
    display_name = "Project Gutenberg"
    supported_domains = ("www.gutenberg.org", "gutenberg.org")
    example_url = "https://www.gutenberg.org/ebooks/1342"

    def __init__(self) -> None:
        super().__init__(SafeHttpFetcher(allowed_domains=self.supported_domains))
        self.meta_calls = 0
        self.list_calls = 0
        self.content_calls = 0
        self.fail_content = False
        self.extra_chapters: list[ChapterSummary] = []

    def can_handle(self, url: str) -> bool:
        return "gutenberg.org" in url

    def is_chapter_url(self, url: str) -> bool:
        return "#" in url

    def extract_novel_metadata(self, url: str) -> NovelMetadata:
        self.meta_calls += 1
        return NovelMetadata(
            title="Pride and Prejudice",
            author="Austen, Jane",
            description="Classic novel.",
            cover_url="https://www.gutenberg.org/cache/epub/1342/pg1342.cover.medium.jpg",
            source_url="https://www.gutenberg.org/ebooks/1342",
            site=self.site_name,
        )

    def extract_chapter_list(self, url: str) -> list[ChapterSummary]:
        self.list_calls += 1
        base = [
            ChapterSummary(
                chapter_number=1,
                title="Chapter I.",
                source_url="https://www.gutenberg.org/cache/epub/1342/pg1342-images.html#Chapter_I",
            ),
            ChapterSummary(
                chapter_number=2,
                title="CHAPTER II.",
                source_url="https://www.gutenberg.org/cache/epub/1342/pg1342-images.html#CHAPTER_II",
            ),
        ]
        return base + self.extra_chapters

    def extract_chapter_content(self, url: str) -> ChapterContent:
        self.content_calls += 1
        if self.fail_content:
            raise FetchError("Source website unavailable.")
        if url.endswith("#CHAPTER_II"):
            return ChapterContent(
                title="CHAPTER II.",
                source_url=url,
                novel_title="Pride and Prejudice",
                novel_source_url="https://www.gutenberg.org/ebooks/1342",
                chapter_number=2,
                paragraphs=["MR. BENNET was among the earliest."],
                content="MR. BENNET was among the earliest.",
            )
        return ChapterContent(
            title="Chapter I.",
            source_url=url,
            novel_title="Pride and Prejudice",
            novel_source_url="https://www.gutenberg.org/ebooks/1342",
            chapter_number=1,
            paragraphs=["First paragraph.", "Second paragraph."],
            content="First paragraph.\n\nSecond paragraph.",
        )


def _make_session():
    engine = create_db_engine("sqlite:///:memory:")
    init_db(engine)
    return create_session_factory(engine)()


def test_duplicate_chapter_url_is_rejected_by_sqlite_constraint() -> None:
    db = _make_session()
    novel = Novel(title="Book", source_url="https://www.gutenberg.org/ebooks/1")
    db.add(novel)
    db.flush()

    db.add(Chapter(novel_id=novel.id, title="Ch 1", source_url="https://www.gutenberg.org/ebooks/1#c1", chapter_number=1))
    db.flush()
    db.add(Chapter(novel_id=novel.id, title="Ch 1 dup", source_url="https://www.gutenberg.org/ebooks/1#c1", chapter_number=2))

    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()
    db.close()


def test_deleting_novel_cascades_chapters_and_reading_progress() -> None:
    db = _make_session()
    novel = Novel(title="Book", source_url="https://www.gutenberg.org/ebooks/1")
    db.add(novel)
    db.flush()
    chapter = Chapter(novel_id=novel.id, title="Ch 1", source_url="https://www.gutenberg.org/ebooks/1#c1", chapter_number=1)
    db.add(chapter)
    db.flush()
    progress = ReadingProgress(novel_id=novel.id, chapter_id=chapter.id, scroll_offset=120.0, completion_percentage=35.0)
    db.add(progress)
    db.commit()

    delete_novel(db, novel.id)

    assert db.execute(select(Novel)).all() == []
    assert db.execute(select(Chapter)).all() == []
    assert db.execute(select(ReadingProgress)).all() == []
    db.close()


def test_cache_freshness_and_expiry_helpers() -> None:
    now = datetime.now(timezone.utc)
    uncached = Chapter(novel_id=1, title="Ch", source_url="u", chapter_number=1, content=None, cached_at=None)
    fresh = Chapter(novel_id=1, title="Ch", source_url="u", chapter_number=1, content="text", cached_at=now - timedelta(hours=1))
    expired = Chapter(novel_id=1, title="Ch", source_url="u", chapter_number=1, content="text", cached_at=now - timedelta(hours=200))

    assert is_cache_fresh(uncached, 168, now=now) is False
    assert is_cache_expired(uncached, 168, now=now) is False
    assert is_cache_fresh(fresh, 168, now=now) is True
    assert is_cache_expired(fresh, 168, now=now) is False
    assert is_cache_fresh(expired, 168, now=now) is False
    assert is_cache_expired(expired, 168, now=now) is True


def test_chapter_service_cache_hit_refresh_and_stale_fallback() -> None:
    db = _make_session()
    adapter = CountingAdapter()
    registry = ScraperRegistry([adapter])

    added = add_or_open_url(db, registry, "https://www.gutenberg.org/ebooks/1342", ttl_hours=168)
    ch1_id = added.chapters[0].id
    assert adapter.content_calls == 0

    # First read: fetches and caches
    first = get_chapter_with_cache(db, registry, ch1_id, ttl_hours=168)
    assert first.from_cache is False
    assert first.cache_stale is False
    assert first.paragraphs == ["First paragraph.", "Second paragraph."]
    assert adapter.content_calls == 1

    # Second read: hits SQLite cache with ZERO outbound calls
    second = get_chapter_with_cache(db, registry, ch1_id, ttl_hours=168)
    assert second.from_cache is True
    assert second.cache_stale is False
    assert adapter.content_calls == 1

    # Manual refresh: re-fetches even when fresh
    refreshed = get_chapter_with_cache(db, registry, ch1_id, ttl_hours=168, refresh=True)
    assert refreshed.from_cache is False
    assert adapter.content_calls == 2

    # Expire cache and simulate upstream failure -> preserved content returned as stale cache
    row = db.get(Chapter, ch1_id)
    assert row is not None
    row.cached_at = datetime.now(timezone.utc) - timedelta(hours=300)
    db.commit()

    adapter.fail_content = True
    stale = get_chapter_with_cache(db, registry, ch1_id, ttl_hours=168)
    assert stale.from_cache is True
    assert stale.cache_stale is True
    assert stale.content == "First paragraph.\n\nSecond paragraph."
    db.close()


def test_refresh_novel_adds_new_chapters_without_duplicates_or_wiping_cache() -> None:
    db = _make_session()
    adapter = CountingAdapter()
    registry = ScraperRegistry([adapter])

    added = add_or_open_url(db, registry, "https://www.gutenberg.org/ebooks/1342", ttl_hours=168)
    ch1_id = added.chapters[0].id
    get_chapter_with_cache(db, registry, ch1_id, ttl_hours=168)

    adapter.extra_chapters = [
        ChapterSummary(
            chapter_number=3,
            title="CHAPTER III.",
            source_url="https://www.gutenberg.org/cache/epub/1342/pg1342-images.html#CHAPTER_III",
        )
    ]

    refreshed = refresh_novel_chapters(db, registry, added.novel.id, ttl_hours=168)
    assert refreshed.added_count == 1
    assert refreshed.total_chapters == 3
    assert refreshed.chapters[0].is_cached is True
    assert refreshed.novel.cached_count == 1
    db.close()


def test_direct_chapter_url_creates_novel_and_caches_chapter() -> None:
    db = _make_session()
    adapter = CountingAdapter()
    registry = ScraperRegistry([adapter])

    result = add_or_open_url(
        db,
        registry,
        "https://www.gutenberg.org/cache/epub/1342/pg1342-images.html#CHAPTER_II",
        ttl_hours=168,
    )

    assert result.url_type == "chapter"
    assert result.novel.title == "Pride and Prejudice"
    assert result.chapter is not None
    assert result.chapter.title == "CHAPTER II."
    assert result.chapter.paragraphs == ["MR. BENNET was among the earliest."]
    assert result.novel.cached_count == 1
    db.close()
