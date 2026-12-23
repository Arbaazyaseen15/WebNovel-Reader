"""Base contract and shared exceptions for website-specific scraper adapters."""

from abc import ABC, abstractmethod

from app.core.security import SafeHttpFetcher
from app.schemas.scrape import ChapterContent, ChapterSummary, NovelMetadata


class ScraperError(Exception):
    """Base error raised by scraper adapters when parsing or extraction fails."""


class UnsupportedSiteError(ScraperError):
    """Raised when no registered adapter recognizes a submitted URL."""


class ChapterNotFoundError(ScraperError):
    """Raised when a requested chapter anchor or section cannot be located."""


class BaseScraperAdapter(ABC):
    """Common interface implemented by every supported website adapter."""

    site_name: str
    display_name: str
    supported_domains: tuple[str, ...]
    example_url: str

    def __init__(self, fetcher: SafeHttpFetcher) -> None:
        self.fetcher = fetcher

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return True if this adapter supports the given URL."""

    @abstractmethod
    def is_chapter_url(self, url: str) -> bool:
        """Return True if the URL points directly to a chapter rather than a novel homepage."""

    @abstractmethod
    def extract_novel_metadata(self, url: str) -> NovelMetadata:
        """Fetch and extract novel title, author, description, and cover metadata."""

    @abstractmethod
    def extract_chapter_list(self, url: str) -> list[ChapterSummary]:
        """Fetch and return the ordered list of available chapters for a novel."""

    @abstractmethod
    def extract_chapter_content(self, url: str) -> ChapterContent:
        """Fetch and return clean plain-text content for a single chapter."""
