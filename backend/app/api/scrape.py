"""Phase 1 scraping inspection and chapter extraction API endpoints."""

from fastapi import APIRouter, HTTPException, Request

from app.core.security import FetchError, UnsafeURLError
from app.schemas.scrape import (
    ChapterContent,
    ScrapeInspectResponse,
    ScrapeUrlRequest,
    SupportedSitesResponse,
)
from app.scrapers.base import ChapterNotFoundError, ScraperError, UnsupportedSiteError
from app.scrapers.registry import ScraperRegistry

router = APIRouter(prefix="/api", tags=["scrape"])


def _get_registry(request: Request) -> ScraperRegistry:
    return request.app.state.scraper_registry


@router.get("/supported-sites", response_model=SupportedSitesResponse)
def list_supported_sites(request: Request) -> SupportedSitesResponse:
    """List the websites currently supported by registered scraper adapters."""
    registry = _get_registry(request)
    return SupportedSitesResponse(sites=registry.list_supported_sites())


@router.post("/scrape/inspect", response_model=ScrapeInspectResponse)
def inspect_url(payload: ScrapeUrlRequest, request: Request) -> ScrapeInspectResponse:
    """Inspect a novel homepage URL or direct chapter URL without persisting to DB yet."""
    registry = _get_registry(request)
    url = payload.url.strip()

    try:
        adapter = registry.resolve(url)
        if adapter.is_chapter_url(url):
            chapter = adapter.extract_chapter_content(url)
            novel_meta = None
            if chapter.novel_source_url:
                try:
                    novel_meta = adapter.extract_novel_metadata(chapter.novel_source_url)
                except (FetchError, ScraperError):
                    novel_meta = None
            return ScrapeInspectResponse(
                url_type="chapter",
                site=adapter.site_name,
                novel=novel_meta,
                chapter=chapter,
            )

        novel = adapter.extract_novel_metadata(url)
        chapters = adapter.extract_chapter_list(url)
        return ScrapeInspectResponse(
            url_type="novel",
            site=adapter.site_name,
            novel=novel,
            chapters=chapters,
        )
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except UnsupportedSiteError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ChapterNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScraperError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/scrape/chapter", response_model=ChapterContent)
def fetch_chapter(payload: ScrapeUrlRequest, request: Request) -> ChapterContent:
    """Extract clean plain-text content for a single chapter URL."""
    registry = _get_registry(request)
    url = payload.url.strip()

    try:
        adapter = registry.resolve(url)
        return adapter.extract_chapter_content(url)
    except UnsafeURLError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except UnsupportedSiteError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ChapterNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ScraperError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
