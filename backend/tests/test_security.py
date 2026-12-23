"""Unit tests for SSRF protection and SafeHttpFetcher."""

import httpx
import pytest

from app.core.security import (
    FetchError,
    SafeHttpFetcher,
    UnsafeURLError,
    is_public_ip,
    resolve_and_validate_host,
    validate_url,
)


@pytest.mark.parametrize(
    "ip",
    [
        "127.0.0.1",
        "10.0.0.1",
        "172.16.5.4",
        "192.168.1.10",
        "169.254.169.254",
        "224.0.0.1",
        "0.0.0.0",
        "::1",
        "fc00::1",
        "fe80::1",
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
    ],
)
def test_is_public_ip_rejects_non_public_addresses(ip: str) -> None:
    assert is_public_ip(ip) is False


def test_is_public_ip_accepts_public_ipv4() -> None:
    assert is_public_ip("152.19.134.47") is True


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "file:///etc/passwd",
        "ftp://www.gutenberg.org/ebooks/1342",
        "javascript:alert(1)",
        "https://user:pass@www.gutenberg.org/ebooks/1342",
        "http://localhost/ebooks/1342",
        "http://sub.localhost/ebooks/1342",
        "http://router.local/",
        "http://127.0.0.1/ebooks/1342",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/ebooks/1342",
        "http://2130706433/ebooks/1342",
        "http://0x7f000001/ebooks/1342",
        "http://0177.0.0.1/ebooks/1342",
        "http://127.1/ebooks/1342",
        "https://www.gutenberg.org\\@evil.com/ebooks/1342",
        "https://www.gutenberg.org:8443/ebooks/1342",
        "http://www.gutenberg.org:443/ebooks/1342",
        "https://www.gutenberg.org:80/ebooks/1342",
        "https://www.gutenberg.org/ebooks/1342\nInjected: true",
    ],
)
def test_validate_url_blocks_unsafe_urls(bad_url: str) -> None:
    with pytest.raises(UnsafeURLError):
        validate_url(bad_url, allowed_domains={"www.gutenberg.org"})


def test_validate_url_enforces_domain_allowlist() -> None:
    with pytest.raises(UnsafeURLError, match="allowlist"):
        validate_url("https://example.com/novel", allowed_domains={"www.gutenberg.org"})


def test_resolve_and_validate_host_blocks_mixed_dns_answers() -> None:
    def mixed_resolver(hostname: str, port: int) -> list[str]:
        return ["152.19.134.47", "127.0.0.1"]

    with pytest.raises(UnsafeURLError, match="non-public IP"):
        resolve_and_validate_host("www.gutenberg.org", 443, resolver=mixed_resolver)


def test_fetcher_pins_ip_and_preserves_host_and_sni() -> None:
    seen_requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        return httpx.Response(
            200,
            headers={"content-type": "text/html; charset=utf-8"},
            content=b"<html><body>Hello</body></html>",
        )

    fetcher = SafeHttpFetcher(
        allowed_domains={"www.gutenberg.org"},
        resolver=lambda host, port: ["152.19.134.47"],
        transport=httpx.MockTransport(handler),
    )

    page = fetcher.fetch_html("https://www.gutenberg.org/ebooks/1342")

    assert page.text() == "<html><body>Hello</body></html>"
    assert len(seen_requests) == 1
    req = seen_requests[0]
    assert req.url.host == "152.19.134.47"
    assert req.headers["host"] == "www.gutenberg.org"
    assert req.extensions["sni_hostname"] == "www.gutenberg.org"


def test_fetcher_blocks_redirect_to_private_ip_or_unlisted_domain() -> None:
    def redirect_to_internal(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://127.0.0.1/admin"})

    fetcher = SafeHttpFetcher(
        allowed_domains={"www.gutenberg.org"},
        resolver=lambda host, port: ["152.19.134.47"],
        transport=httpx.MockTransport(redirect_to_internal),
    )
    with pytest.raises(UnsafeURLError):
        fetcher.fetch_html("https://www.gutenberg.org/ebooks/1342")

    def redirect_to_other_domain(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://evil.example/payload"})

    fetcher2 = SafeHttpFetcher(
        allowed_domains={"www.gutenberg.org"},
        resolver=lambda host, port: ["152.19.134.47"],
        transport=httpx.MockTransport(redirect_to_other_domain),
    )
    with pytest.raises(UnsafeURLError, match="allowlist"):
        fetcher2.fetch_html("https://www.gutenberg.org/ebooks/1342")

    def protocol_relative_redirect(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "//evil.example/payload"})

    fetcher3 = SafeHttpFetcher(
        allowed_domains={"www.gutenberg.org"},
        resolver=lambda host, port: ["152.19.134.47"],
        transport=httpx.MockTransport(protocol_relative_redirect),
    )
    with pytest.raises(UnsafeURLError, match="allowlist"):
        fetcher3.fetch_html("https://www.gutenberg.org/ebooks/1342")


def test_fetcher_follows_safe_redirect_and_updates_final_url() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/ebooks/1342.html.images":
            return httpx.Response(
                302,
                headers={"location": "/cache/epub/1342/pg1342-images.html"},
            )
        return httpx.Response(
            200,
            headers={"content-type": "text/html; charset=utf-8"},
            content=b"<html><body>Book</body></html>",
        )

    fetcher = SafeHttpFetcher(
        allowed_domains={"www.gutenberg.org"},
        resolver=lambda host, port: ["152.19.134.47"],
        transport=httpx.MockTransport(handler),
    )

    page = fetcher.fetch_html("https://www.gutenberg.org/ebooks/1342.html.images")
    assert page.url == "https://www.gutenberg.org/cache/epub/1342/pg1342-images.html"


def test_fetcher_enforces_max_redirects() -> None:
    def loop_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "/ebooks/1342"})

    fetcher = SafeHttpFetcher(
        allowed_domains={"www.gutenberg.org"},
        max_redirects=2,
        resolver=lambda host, port: ["152.19.134.47"],
        transport=httpx.MockTransport(loop_handler),
    )

    with pytest.raises(FetchError, match="redirect limit"):
        fetcher.fetch_html("https://www.gutenberg.org/ebooks/1342")


def test_fetcher_rejects_unsupported_content_type() -> None:
    def json_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "application/json"},
            content=b'{"ok": true}',
        )

    fetcher = SafeHttpFetcher(
        allowed_domains={"www.gutenberg.org"},
        resolver=lambda host, port: ["152.19.134.47"],
        transport=httpx.MockTransport(json_handler),
    )

    with pytest.raises(FetchError, match="Unsupported content type"):
        fetcher.fetch_html("https://www.gutenberg.org/ebooks/1342")


def test_fetcher_enforces_response_size_limit() -> None:
    def large_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"a" * 2048,
        )

    fetcher = SafeHttpFetcher(
        allowed_domains={"www.gutenberg.org"},
        max_response_bytes=1024,
        resolver=lambda host, port: ["152.19.134.47"],
        transport=httpx.MockTransport(large_handler),
    )

    with pytest.raises(FetchError, match="maximum allowed size"):
        fetcher.fetch_html("https://www.gutenberg.org/ebooks/1342")
