"""Cache freshness and non-destructive expiry helpers."""

from datetime import datetime, timedelta, timezone

from app.database.models import Chapter


def ensure_utc(dt: datetime) -> datetime:
    """Normalize SQLite timestamps (which may be naive) into UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_chapter_cached(chapter: Chapter) -> bool:
    """Return True if a chapter has stored text content."""
    return chapter.content is not None and chapter.content != ""


def is_cache_expired(
    chapter: Chapter,
    ttl_hours: int,
    *,
    now: datetime | None = None,
) -> bool:
    """Return True when cached content exists and is older than ``ttl_hours``.

    Expired content is never deleted; callers may still fall back to it if
    an upstream refresh fails.
    """
    if not is_chapter_cached(chapter) or chapter.cached_at is None:
        return False
    if ttl_hours <= 0:
        return True
    current = ensure_utc(now) if now else datetime.now(timezone.utc)
    cached_at = ensure_utc(chapter.cached_at)
    return current - cached_at >= timedelta(hours=ttl_hours)


def is_cache_fresh(
    chapter: Chapter,
    ttl_hours: int,
    *,
    now: datetime | None = None,
) -> bool:
    """Return True when cached content exists and has not expired."""
    return is_chapter_cached(chapter) and not is_cache_expired(
        chapter, ttl_hours, now=now
    )
