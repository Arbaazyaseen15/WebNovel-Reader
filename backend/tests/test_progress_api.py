"""API tests for Phase 4 reading progress persistence."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.connection import create_db_engine, create_session_factory, init_db
from app.database.models import Chapter, Novel
from app.main import create_app
from app.scrapers.registry import ScraperRegistry
from tests.test_database_and_cache import CountingAdapter


def _setup():
    engine = create_db_engine("sqlite:///:memory:")
    init_db(engine)
    session_factory = create_session_factory(engine)

    with session_factory() as db:
        n1 = Novel(title="Pride and Prejudice", author="Austen", source_url="https://www.gutenberg.org/ebooks/1342")
        n2 = Novel(title="Moby Dick", author="Melville", source_url="https://www.gutenberg.org/ebooks/2701")
        db.add_all([n1, n2])
        db.flush()
        c1 = Chapter(novel_id=n1.id, title="Chapter I.", source_url="https://www.gutenberg.org/ebooks/1342#1", chapter_number=1)
        c2 = Chapter(novel_id=n1.id, title="CHAPTER II.", source_url="https://www.gutenberg.org/ebooks/1342#2", chapter_number=2)
        c3 = Chapter(novel_id=n2.id, title="Loomings", source_url="https://www.gutenberg.org/ebooks/2701#1", chapter_number=1)
        db.add_all([c1, c2, c3])
        db.commit()
        ids = (n1.id, c1.id, c2.id, n2.id, c3.id)

    app = create_app(
        Settings(environment="test", database_url="sqlite:///:memory:"),
        scraper_registry=ScraperRegistry([CountingAdapter()]),
        db_engine=engine,
    )
    return TestClient(app), ids


def test_progress_upsert_ordering_and_cascade_delete() -> None:
    client, (n1, c1, c2, n2, c3) = _setup()

    assert client.get("/api/progress").json() == []
    assert client.get(f"/api/progress/{n1}").json() is None

    # Save initial progress for novel 1
    r1 = client.put(
        f"/api/progress/{n1}",
        json={"chapter_id": c1, "scroll_offset": 240.5, "completion_percentage": 42.3},
    )
    assert r1.status_code == 200
    assert r1.json()["scroll_offset"] == 240.5
    assert r1.json()["completion_percentage"] == 42.3

    # Update novel 1 progress (upsert, no duplicates)
    r2 = client.put(
        f"/api/progress/{n1}",
        json={"chapter_id": c2, "scroll_offset": 80.0, "completion_percentage": 15.0},
    )
    assert r2.status_code == 200
    assert r2.json()["chapter_id"] == c2
    assert len(client.get("/api/progress").json()) == 1

    # Save novel 2 progress -> becomes most recent
    r3 = client.put(
        f"/api/progress/{n2}",
        json={"chapter_id": c3, "scroll_offset": 120.0, "completion_percentage": 60.0},
    )
    assert r3.status_code == 200
    recent = client.get("/api/progress").json()
    assert [item["novel_id"] for item in recent] == [n2, n1]

    # Deleting novel 2 cascades and removes its progress
    assert client.delete(f"/api/novels/{n2}").status_code == 204
    assert [item["novel_id"] for item in client.get("/api/progress").json()] == [n1]


def test_progress_rejects_cross_novel_chapter_and_invalid_bounds() -> None:
    client, (n1, _, _, _, c3) = _setup()

    # Cross-novel mismatch
    mismatch = client.put(
        f"/api/progress/{n1}",
        json={"chapter_id": c3, "scroll_offset": 0, "completion_percentage": 0},
    )
    assert mismatch.status_code == 400

    # Validation bounds
    bad_pct = client.put(
        f"/api/progress/{n1}",
        json={"chapter_id": c3, "scroll_offset": 0, "completion_percentage": 150},
    )
    assert bad_pct.status_code == 422

    bad_scroll = client.put(
        f"/api/progress/{n1}",
        json={"chapter_id": c3, "scroll_offset": -5, "completion_percentage": 10},
    )
    assert bad_scroll.status_code == 422

    # Missing novel / chapter
    assert client.get("/api/progress/999").status_code == 404
    assert (
        client.put(
            "/api/progress/999",
            json={"chapter_id": 1, "scroll_offset": 0, "completion_percentage": 0},
        ).status_code
        == 404
    )
