"""Pydantic models for novel metadata, chapter listings, and extracted chapter text."""

from typing import Literal

from pydantic import BaseModel, Field


class NovelMetadata(BaseModel):
    """Extracted metadata for a novel/book homepage."""

    title: str
    author: str | None = None
    description: str | None = None
    cover_url: str | None = None
    source_url: str
    site: str
    language: str | None = None


class ChapterSummary(BaseModel):
    """Entry in a novel's discovered chapter directory."""

    chapter_number: int = Field(ge=1)
    title: str
    source_url: str


class ChapterContent(BaseModel):
    """Extracted, sanitized plain-text content for a single chapter."""

    title: str
    source_url: str
    novel_title: str | None = None
    novel_source_url: str | None = None
    chapter_number: int | None = Field(default=None, ge=1)
    paragraphs: list[str]
    content: str
    prev_chapter_url: str | None = None
    next_chapter_url: str | None = None


class SupportedSite(BaseModel):
    """Information about a registered scraper adapter."""

    name: str
    display_name: str
    domains: list[str]
    example_url: str


class SupportedSitesResponse(BaseModel):
    """List of websites supported by the scraping engine."""

    sites: list[SupportedSite]


class ScrapeUrlRequest(BaseModel):
    """Request payload carrying a user-submitted novel or chapter URL."""

    url: str = Field(min_length=1, max_length=2048)


class ScrapeInspectResponse(BaseModel):
    """Result of inspecting either a novel homepage URL or a direct chapter URL."""

    url_type: Literal["novel", "chapter"]
    site: str
    novel: NovelMetadata | None = None
    chapters: list[ChapterSummary] = Field(default_factory=list)
    chapter: ChapterContent | None = None
