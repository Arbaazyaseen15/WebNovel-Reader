"""API endpoint tests for Phase 1 scraping routes."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import FetchedPage, SafeHttpFetcher
from app.main import create_app
from app.scrapers.registry import ScraperRegistry
from app.scrapers.sites.gutenberg import GutenbergAdapter

FIXTURES_DIR = Path(__file__).parent / "fixtures"
BOOK_URL = "https://www.gutenberg.org/cache/epub/1342/pg1342-images.html"


class StubFetcher(SafeHttpFetcher):
    def __init__(self) -> None:
        super().__init__(allowed_domains={"www.gutenberg.org", "gutenberg.org"})
        self.meta_html = (FIXTURES_DIR / "gutenberg_1342_meta.html").read_text(encoding="utf-8")
        self.book_html = (FIXTURES_DIR / "gutenberg_1342_book.html").read_text(encoding="utf-8")

    def fetch_html(self, url: str) -> FetchedPage:
        base_url = url.split("#", 1)[0]
        if base_url == "https://www.gutenberg.org/ebooks/1342":
            return FetchedPage(url=base_url, content=self.meta_html.encode("utf-8"), content_type="text/html", encoding="utf-8")
        return FetchedPage(url=BOOK_URL, content=self.book_html.encode("utf-8"), content_type="text/html", encoding="utf-8")


def _build_client() -> TestClient:
    registry = ScraperRegistry([GutenbergAdapter(StubFetcher())])
    app = create_app(Settings(environment="test"), scraper_registry=registry)
    return TestClient(app)


def test_supported_sites_endpoint() -> None:
    client = _build_client()
    response = client.get("/api/supported-sites")

    assert response.status_code == 200
    data = response.json()
    assert len(data["sites"]) == 1
    assert data["sites"][0]["name"] == "gutenberg"


def test_inspect_novel_homepage_returns_metadata_and_chapters() -> None:
    client = _build_client()
    response = client.post(
        "/api/scrape/inspect",
        json={"url": "https://www.gutenberg.org/ebooks/1342"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["url_type"] == "novel"
    assert data["novel"]["title"] == "Pride and Prejudice"
    assert len(data["chapters"]) == 3


def test_inspect_direct_chapter_url_returns_chapter_content() -> None:
    client = _build_client()
    response = client.post(
        "/api/scrape/inspect",
        json={"url": f"{BOOK_URL}#CHAPTER_II"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["url_type"] == "chapter"
    assert data["chapter"]["title"] == "CHAPTER II."
    assert data["chapter"]["paragraphs"][0].startswith("MR. BENNET")


def test_scrape_chapter_endpoint_returns_clean_paragraphs() -> None:
    client = _build_client()
    response = client.post(
        "/api/scrape/chapter",
        json={"url": f"{BOOK_URL}#Chapter_I"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Chapter I."
    assert "should-be-stripped" not in data["content"]


def test_inspect_blocks_unsafe_url_with_400() -> None:
    client = _build_client()
    response = client.post(
        "/api/scrape/inspect",
        json={"url": "http://127.0.0.1/secret"},
    )

    assert response.status_code == 400


def test_inspect_rejects_unsupported_website_with_422() -> None:
    client = _build_client()
    response = client.post(
        "/api/scrape/inspect",
        json={"url": "https://example.com/some-novel"},
    )

    assert response.status_code == 422
    assert "Project Gutenberg" in response.json()["detail"]


def test_scrape_chapter_returns_404_for_missing_anchor() -> None:
    client = _build_client()
    response = client.post(
        "/api/scrape/chapter",
        json={"url": f"{BOOK_URL}#MISSING"},
    )

    assert response.status_code == 404
