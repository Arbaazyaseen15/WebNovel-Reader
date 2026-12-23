"""Offline fixture tests for the Project Gutenberg scraper adapter and registry."""

from pathlib import Path

import pytest

from app.core.security import FetchedPage, SafeHttpFetcher
from app.scrapers.base import ChapterNotFoundError, UnsupportedSiteError
from app.scrapers.registry import ScraperRegistry
from app.scrapers.sites.gutenberg import GutenbergAdapter

FIXTURES_DIR = Path(__file__).parent / "fixtures"
BOOK_URL = "https://www.gutenberg.org/cache/epub/1342/pg1342-images.html"


class FakeFetcher(SafeHttpFetcher):
    """In-memory fetcher serving local HTML fixtures with zero network calls."""

    def __init__(self, mapping: dict[str, str]) -> None:
        super().__init__(allowed_domains={"www.gutenberg.org", "gutenberg.org"})
        self._mapping = mapping

    def fetch_html(self, url: str) -> FetchedPage:
        base_url = url.split("#", 1)[0]
        if base_url == "https://www.gutenberg.org/ebooks/1342.html.images":
            return FetchedPage(
                url=BOOK_URL,
                content=self._mapping[BOOK_URL].encode("utf-8"),
                content_type="text/html",
                encoding="utf-8",
            )
        return FetchedPage(
            url=base_url,
            content=self._mapping[base_url].encode("utf-8"),
            content_type="text/html",
            encoding="utf-8",
        )


def _make_adapter() -> GutenbergAdapter:
    meta_html = (FIXTURES_DIR / "gutenberg_1342_meta.html").read_text(encoding="utf-8")
    book_html = (FIXTURES_DIR / "gutenberg_1342_book.html").read_text(encoding="utf-8")
    fetcher = FakeFetcher(
        {
            "https://www.gutenberg.org/ebooks/1342": meta_html,
            BOOK_URL: book_html,
        }
    )
    return GutenbergAdapter(fetcher)


def test_can_handle_and_is_chapter_url() -> None:
    adapter = _make_adapter()

    assert adapter.can_handle("https://www.gutenberg.org/ebooks/1342") is True
    assert adapter.can_handle("https://gutenberg.org/ebooks/1342") is True
    assert adapter.can_handle(f"{BOOK_URL}#CHAPTER_II") is True
    assert adapter.can_handle("https://www.gutenberg.org/about/") is False
    assert adapter.can_handle("https://example.com/ebooks/1342") is False

    assert adapter.is_chapter_url("https://www.gutenberg.org/ebooks/1342") is False
    assert adapter.is_chapter_url(f"{BOOK_URL}#CHAPTER_II") is True


def test_registry_rejects_unsupported_site() -> None:
    registry = ScraperRegistry([_make_adapter()])
    with pytest.raises(UnsupportedSiteError, match="Project Gutenberg"):
        registry.resolve("https://example.com/novel/sample")


def test_extract_novel_metadata_from_fixture() -> None:
    adapter = _make_adapter()
    meta = adapter.extract_novel_metadata("https://www.gutenberg.org/ebooks/1342")

    assert meta.title == "Pride and Prejudice"
    assert meta.author == "Austen, Jane, 1775-1817"
    assert meta.language == "English"
    assert meta.site == "gutenberg"
    assert meta.cover_url == "https://www.gutenberg.org/cache/epub/1342/pg1342.cover.medium.jpg"


def test_extract_chapter_list_cleans_captions_and_skips_boilerplate() -> None:
    adapter = _make_adapter()
    chapters = adapter.extract_chapter_list("https://www.gutenberg.org/ebooks/1342")

    assert [(c.chapter_number, c.title) for c in chapters] == [
        (1, "Chapter I."),
        (2, "CHAPTER II."),
        (3, "CHAPTER XXVII."),
    ]
    assert chapters[1].source_url == f"{BOOK_URL}#CHAPTER_II"


def test_extract_chapter_content_preserves_dropcaps_and_strips_scripts_and_footer() -> None:
    adapter = _make_adapter()

    ch1 = adapter.extract_chapter_content(f"{BOOK_URL}#Chapter_I")
    assert ch1.title == "Chapter I."
    assert ch1.chapter_number == 1
    assert ch1.prev_chapter_url is None
    assert ch1.next_chapter_url == f"{BOOK_URL}#CHAPTER_II"
    assert ch1.paragraphs[0].startswith("IT is a truth universally acknowledged")
    assert "{3}" not in ch1.content
    assert "should-be-stripped" not in ch1.content
    assert "window.evil" not in ch1.content

    ch2 = adapter.extract_chapter_content(f"{BOOK_URL}#CHAPTER_II")
    assert ch2.paragraphs[0].startswith("MR. BENNET was among the earliest")
    assert ch2.prev_chapter_url == f"{BOOK_URL}#Chapter_I"
    assert ch2.next_chapter_url == f"{BOOK_URL}#CHAPTER_XXVII"

    ch3 = adapter.extract_chapter_content(f"{BOOK_URL}#CHAPTER_XXVII")
    assert "License text" not in ch3.content
    assert ch3.next_chapter_url is None


def test_extract_chapter_content_raises_for_missing_anchor() -> None:
    adapter = _make_adapter()
    with pytest.raises(ChapterNotFoundError, match="NO_SUCH_CHAPTER"):
        adapter.extract_chapter_content(f"{BOOK_URL}#NO_SUCH_CHAPTER")
