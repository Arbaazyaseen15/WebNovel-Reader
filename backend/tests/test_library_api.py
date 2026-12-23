"""API tests for Phase 2 local library and cached chapter endpoints."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.connection import create_db_engine
from app.main import create_app
from app.scrapers.registry import ScraperRegistry
from tests.test_database_and_cache import CountingAdapter


def _build_test_app():
    adapter = CountingAdapter()
    registry = ScraperRegistry([adapter])
    engine = create_db_engine("sqlite:///:memory:")
    app = create_app(
        Settings(environment="test", database_url="sqlite:///:memory:"),
        scraper_registry=registry,
        db_engine=engine,
    )
    return TestClient(app), adapter


def test_full_library_lifecycle_with_caching() -> None:
    client, adapter = _build_test_app()

    # Empty library initially
    assert client.get("/api/novels").json() == []

    # Add novel homepage URL
    add_res = client.post(
        "/api/novels",
        json={"url": "https://www.gutenberg.org/ebooks/1342"},
    )
    assert add_res.status_code == 201
    added = add_res.json()
    novel_id = added["novel"]["id"]
    ch1_id = added["chapters"][0]["id"]
    assert added["url_type"] == "novel"
    assert added["novel"]["chapter_count"] == 2
    assert added["novel"]["cached_count"] == 0

    # List library shows saved novel
    listing = client.get("/api/novels")
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    # Fetch chapter first time -> scrapes & caches
    ch_res_1 = client.get(f"/api/chapters/{ch1_id}")
    assert ch_res_1.status_code == 200
    assert ch_res_1.json()["from_cache"] is False
    assert adapter.content_calls == 1

    # Fetch chapter second time -> served from SQLite cache
    ch_res_2 = client.get(f"/api/chapters/{ch1_id}")
    assert ch_res_2.status_code == 200
    assert ch_res_2.json()["from_cache"] is True
    assert adapter.content_calls == 1

    # Novel detail reflects 1 cached chapter
    detail = client.get(f"/api/novels/{novel_id}")
    assert detail.status_code == 200
    assert detail.json()["novel"]["cached_count"] == 1
    assert detail.json()["chapters"][0]["is_cached"] is True

    # Manual refresh bypasses cache
    ch_res_3 = client.get(f"/api/chapters/{ch1_id}?refresh=true")
    assert ch_res_3.status_code == 200
    assert ch_res_3.json()["from_cache"] is False
    assert adapter.content_calls == 2

    # Refresh novel directory endpoint
    ref_res = client.post(f"/api/novels/{novel_id}/refresh")
    assert ref_res.status_code == 200
    assert ref_res.json()["added_count"] == 0

    # Delete novel removes it and its chapters
    del_res = client.delete(f"/api/novels/{novel_id}")
    assert del_res.status_code == 204
    assert client.get(f"/api/novels/{novel_id}").status_code == 404
    assert client.get(f"/api/chapters/{ch1_id}").status_code == 404


def test_add_novel_rejects_unsafe_and_unsupported_urls() -> None:
    client, _ = _build_test_app()

    assert client.post("/api/novels", json={"url": "http://127.0.0.1/secret"}).status_code == 400
    assert client.post("/api/novels", json={"url": "https://example.com/book"}).status_code == 422


def test_missing_novel_and_chapter_return_404() -> None:
    client, _ = _build_test_app()

    assert client.get("/api/novels/999").status_code == 404
    assert client.post("/api/novels/999/refresh").status_code == 404
    assert client.delete("/api/novels/999").status_code == 404
    assert client.get("/api/chapters/999").status_code == 404
