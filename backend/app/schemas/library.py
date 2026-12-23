"""Pydantic schemas for local library management and cached chapter responses."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class NovelSummary(BaseModel):
    """Novel summary displayed in the Local Library list."""

    id: int
    title: str
    author: str | None = None
    description: str | None = None
    cover_url: str | None = None
    source_url: str
    chapter_count: int = 0
    cached_count: int = 0
    created_at: datetime
    updated_at: datetime


class ChapterListItem(BaseModel):
    """Chapter directory entry including local cache status."""

    id: int
    novel_id: int
    chapter_number: int = Field(ge=1)
    title: str
    source_url: str
    is_cached: bool
    cached_at: datetime | None = None
    is_cache_expired: bool = False


class NovelDetailResponse(BaseModel):
    """Full saved novel metadata and its ordered chapter directory."""

    novel: NovelSummary
    chapters: list[ChapterListItem]


class AddNovelRequest(BaseModel):
    """Request body for adding a novel homepage URL or direct chapter URL."""

    url: str = Field(min_length=1, max_length=2048)


class CachedChapterResponse(BaseModel):
    """Chapter plain-text content served from SQLite cache or freshly scraped."""

    id: int
    novel_id: int
    novel_title: str
    chapter_number: int = Field(ge=1)
    title: str
    source_url: str
    paragraphs: list[str]
    content: str
    cached_at: datetime | None = None
    from_cache: bool
    cache_stale: bool = False
    prev_chapter_id: int | None = None
    next_chapter_id: int | None = None


class AddNovelResponse(BaseModel):
    """Response returned when adding a novel URL or direct chapter URL to the library."""

    url_type: Literal["novel", "chapter"]
    novel: NovelSummary
    chapters: list[ChapterListItem] = Field(default_factory=list)
    chapter: CachedChapterResponse | None = None


class RefreshNovelResponse(BaseModel):
    """Summary returned after refreshing a saved novel's chapter directory."""

    novel: NovelSummary
    added_count: int
    total_chapters: int
    chapters: list[ChapterListItem]
