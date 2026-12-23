"""Pydantic schemas for reading progress persistence."""

from datetime import datetime

from pydantic import BaseModel, Field


class SaveProgressRequest(BaseModel):
    """Payload submitted to save the user's current reading position."""

    chapter_id: int = Field(ge=1)
    scroll_offset: float = Field(ge=0.0)
    completion_percentage: float = Field(ge=0.0, le=100.0)


class ReadingProgressResponse(BaseModel):
    """Reading progress record enriched with novel and chapter labels."""

    novel_id: int
    novel_title: str
    novel_author: str | None = None
    novel_cover_url: str | None = None
    chapter_id: int
    chapter_number: int
    chapter_title: str
    scroll_offset: float
    completion_percentage: float
    updated_at: datetime
