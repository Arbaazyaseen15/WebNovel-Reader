"""Registry mapping supported URLs to their corresponding scraper adapters."""

from app.core.config import Settings
from app.core.security import SafeHttpFetcher, UnsafeURLError, validate_url
from app.schemas.scrape import SupportedSite
from app.scrapers.base import BaseScraperAdapter, UnsupportedSiteError
from app.scrapers.sites.gutenberg import GutenbergAdapter


class ScraperRegistry:
    """Central registry of enabled website adapters."""

    def __init__(self, adapters: list[BaseScraperAdapter]) -> None:
        self._adapters = list(adapters)

    @property
    def adapters(self) -> tuple[BaseScraperAdapter, ...]:
        return tuple(self._adapters)

    def supported_domains(self) -> frozenset[str]:
        domains: set[str] = set()
        for adapter in self._adapters:
            domains.update(d.lower().rstrip(".") for d in adapter.supported_domains)
        return frozenset(domains)

    def list_supported_sites(self) -> list[SupportedSite]:
        return [
            SupportedSite(
                name=adapter.site_name,
                display_name=adapter.display_name,
                domains=list(adapter.supported_domains),
                example_url=adapter.example_url,
            )
            for adapter in self._adapters
        ]

    def resolve(self, url: str) -> BaseScraperAdapter:
        """Validate URL basics and return the adapter that handles it."""
        # First validate scheme/syntax/port/IP without domain allowlist so
        # unsafe URLs (e.g. file://, http://127.0.0.1) surface as UnsafeURLError.
        validate_url(url, allowed_domains=None)

        for adapter in self._adapters:
            if adapter.can_handle(url):
                return adapter

        supported = ", ".join(
            f"{adapter.display_name} ({', '.join(adapter.supported_domains)})"
            for adapter in self._adapters
        )
        raise UnsupportedSiteError(
            f"This website is not currently supported. Supported sites: {supported}."
        )


def build_default_registry(settings: Settings) -> ScraperRegistry:
    """Create the default registry with explicitly enabled adapters."""
    configured_domains = {d.lower().rstrip(".") for d in settings.allowed_scrape_domains}
    gutenberg_domains = tuple(
        d for d in GutenbergAdapter.supported_domains if d in configured_domains
    )
    if not gutenberg_domains:
        gutenberg_domains = GutenbergAdapter.supported_domains

    fetcher = SafeHttpFetcher(
        allowed_domains=gutenberg_domains,
        connect_timeout=settings.http_connect_timeout_seconds,
        read_timeout=settings.http_read_timeout_seconds,
        max_redirects=settings.max_redirects,
        max_response_bytes=settings.max_response_bytes,
        user_agent=settings.scraper_user_agent,
    )
    return ScraperRegistry([GutenbergAdapter(fetcher)])
