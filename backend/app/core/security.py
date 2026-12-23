"""SSRF-safe URL validation and outbound HTTP fetching utilities."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpx

ALLOWED_SCHEMES = frozenset({"http", "https"})
ALLOWED_PORTS = frozenset({80, 443})
ALLOWED_CONTENT_TYPES = frozenset({"text/html", "application/xhtml+xml"})
REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
BLOCKED_HOSTNAMES = frozenset({"localhost", "localhost.localdomain"})


class SecurityError(Exception):
    """Base exception for security policy violations."""


class UnsafeURLError(SecurityError):
    """Raised when a URL fails syntax, scheme, port, domain, or IP checks."""


class FetchError(Exception):
    """Raised when an outbound HTTP fetch fails safely."""


@dataclass(frozen=True)
class FetchedPage:
    """Validated HTTP response payload returned by SafeHttpFetcher."""

    url: str
    content: bytes
    content_type: str
    encoding: str | None = None

    def text(self) -> str:
        """Decode response bytes safely into text."""
        candidates = []
        if self.encoding:
            candidates.append(self.encoding)
        candidates.extend(["utf-8", "latin-1"])
        for enc in candidates:
            try:
                return self.content.decode(enc)
            except (LookupError, UnicodeDecodeError):
                continue
        return self.content.decode("utf-8", errors="replace")


def _parse_ip(raw_ip: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    """Parse an IP literal, stripping any IPv6 zone identifier if present."""
    cleaned = raw_ip.split("%", 1)[0]
    return ipaddress.ip_address(cleaned)


def is_public_ip(raw_ip: str) -> bool:
    """Return True only when an IP address is publicly routable."""
    try:
        ip = _parse_ip(raw_ip)
    except ValueError:
        return False

    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped

    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _normalize_hostname(hostname: str) -> str:
    return hostname.strip().lower().rstrip(".")


def _is_noncanonical_ipv4_literal(hostname: str) -> bool:
    """Detect obfuscated IPv4 notations (decimal, hex, octal, shorthand) like 2130706433 or 127.1."""
    try:
        _parse_ip(hostname)
        return False
    except ValueError:
        pass
    try:
        socket.inet_aton(hostname)
        return True
    except OSError:
        return False


def validate_url(
    raw_url: str,
    allowed_domains: Iterable[str] | None = None,
) -> tuple[str, str, int]:
    """Validate URL syntax, scheme, port, hostname, and domain allowlist.

    Returns a tuple of ``(normalized_scheme, normalized_hostname, port)``.
    """
    if not raw_url or not isinstance(raw_url, str):
        raise UnsafeURLError("URL must be a non-empty string.")

    url = raw_url.strip()
    if any(ch.isspace() or ord(ch) < 0x20 for ch in url):
        raise UnsafeURLError("URL must not contain whitespace or control characters.")

    if "\\" in url:
        raise UnsafeURLError("URL must not contain backslashes.")

    parsed = urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeURLError(f"Unsupported URL scheme '{scheme or 'missing'}'. Only HTTP and HTTPS are allowed.")

    if parsed.username is not None or parsed.password is not None:
        raise UnsafeURLError("URLs containing embedded credentials are not allowed.")

    if not parsed.hostname:
        raise UnsafeURLError("URL must include a valid hostname.")

    hostname = _normalize_hostname(parsed.hostname)
    if not hostname:
        raise UnsafeURLError("URL hostname cannot be empty.")

    if hostname in BLOCKED_HOSTNAMES or hostname.endswith(".localhost") or hostname.endswith(".local"):
        raise UnsafeURLError("Localhost and local network hostnames are not allowed.")

    if _is_noncanonical_ipv4_literal(hostname):
        raise UnsafeURLError("Obfuscated or non-canonical IP literals are not allowed.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise UnsafeURLError("URL contains an invalid port.") from exc

    if port is None:
        port = 443 if scheme == "https" else 80
    elif port not in ALLOWED_PORTS or (scheme == "https" and port != 443) or (scheme == "http" and port != 80):
        raise UnsafeURLError(f"Port {port} is not allowed for scheme '{scheme}'.")

    # Reject raw IP literals that are non-public immediately.
    try:
        _parse_ip(hostname)
    except ValueError:
        pass
    else:
        if not is_public_ip(hostname):
            raise UnsafeURLError("Private, loopback, link-local, or reserved IP addresses are not allowed.")

    if allowed_domains is not None:
        normalized_allowlist = {_normalize_hostname(d) for d in allowed_domains if d.strip()}
        if hostname not in normalized_allowlist:
            raise UnsafeURLError(f"Domain '{hostname}' is not in the supported allowlist.")

    return scheme, hostname, port


def default_dns_resolver(hostname: str, port: int) -> list[str]:
    """Resolve hostname via system DNS into deduplicated IP address strings."""
    infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    ips: list[str] = []
    seen: set[str] = set()
    for info in infos:
        ip_str = info[4][0]
        if ip_str not in seen:
            seen.add(ip_str)
            ips.append(ip_str)
    return ips


def resolve_and_validate_host(
    hostname: str,
    port: int,
    resolver: Callable[[str, int], list[str]] = default_dns_resolver,
) -> str:
    """Resolve ``hostname``, verify every returned IP is public, and return the pinned IP."""
    try:
        _parse_ip(hostname)
    except ValueError:
        pass
    else:
        if not is_public_ip(hostname):
            raise UnsafeURLError("Target IP address is not publicly routable.")
        return hostname

    try:
        resolved_ips = resolver(hostname, port)
    except OSError as exc:
        raise FetchError(f"Could not resolve hostname '{hostname}'.") from exc

    if not resolved_ips:
        raise FetchError(f"No IP addresses found for hostname '{hostname}'.")

    for ip_str in resolved_ips:
        if not is_public_ip(ip_str):
            raise UnsafeURLError(
                f"Hostname '{hostname}' resolved to a non-public IP address and was blocked."
            )

    return resolved_ips[0]


def _build_pinned_url(original_url: str, pinned_ip: str, scheme: str, port: int) -> str:
    """Rewrite a validated URL to connect directly to ``pinned_ip`` (mitigates DNS rebinding)."""
    parsed = urlparse(original_url)
    ip_host = f"[{pinned_ip}]" if ":" in pinned_ip else pinned_ip
    default_port = 443 if scheme == "https" else 80
    netloc = ip_host if port == default_port else f"{ip_host}:{port}"
    return parsed._replace(netloc=netloc, fragment="").geturl()


def extract_media_type(content_type_header: str | None) -> str:
    """Extract lowercase media type from a Content-Type header."""
    if not content_type_header:
        return ""
    return content_type_header.split(";", 1)[0].strip().lower()


def _extract_charset(content_type_header: str | None) -> str | None:
    if not content_type_header:
        return None
    for part in content_type_header.split(";")[1:]:
        key, sep, value = part.partition("=")
        if sep and key.strip().lower() == "charset":
            return value.strip().strip('"').strip("'") or None
    return None


class SafeHttpFetcher:
    """Outbound HTTP fetcher with SSRF, redirect, DNS rebinding, size, and type protections."""

    def __init__(
        self,
        *,
        allowed_domains: Iterable[str],
        connect_timeout: float = 5.0,
        read_timeout: float = 15.0,
        max_redirects: int = 5,
        max_response_bytes: int = 5 * 1024 * 1024,
        user_agent: str = "WebNovelReader/0.1 (local personal reader)",
        resolver: Callable[[str, int], list[str]] = default_dns_resolver,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.allowed_domains = frozenset(_normalize_hostname(d) for d in allowed_domains if d.strip())
        self.timeout = httpx.Timeout(
            connect=connect_timeout,
            read=read_timeout,
            write=read_timeout,
            pool=connect_timeout,
        )
        self.max_redirects = max_redirects
        self.max_response_bytes = max_response_bytes
        self.user_agent = user_agent
        self.resolver = resolver
        self.transport = transport

    def fetch_html(self, url: str) -> FetchedPage:
        """Fetch an HTML document safely with full validation on every redirect hop."""
        current_url = url.strip()

        with httpx.Client(
            follow_redirects=False,
            timeout=self.timeout,
            verify=True,
            transport=self.transport,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml;q=0.9",
                "Accept-Language": "en-US,en;q=0.8",
            },
        ) as client:
            for redirect_count in range(self.max_redirects + 1):
                scheme, hostname, port = validate_url(
                    current_url,
                    allowed_domains=self.allowed_domains,
                )
                pinned_ip = resolve_and_validate_host(hostname, port, resolver=self.resolver)
                pinned_url = _build_pinned_url(current_url, pinned_ip, scheme, port)

                request_headers = {"Host": hostname}
                extensions = {"sni_hostname": hostname} if scheme == "https" else {}

                try:
                    with client.stream(
                        "GET",
                        pinned_url,
                        headers=request_headers,
                        extensions=extensions,
                    ) as response:
                        if response.status_code in REDIRECT_STATUS_CODES:
                            location = response.headers.get("location")
                            if not location:
                                raise FetchError("Redirect response is missing a Location header.")
                            if redirect_count >= self.max_redirects:
                                raise FetchError("Maximum redirect limit exceeded.")
                            current_url = urljoin(current_url, location.strip())
                            continue

                        if response.status_code >= 400:
                            raise FetchError(
                                f"Source website returned HTTP {response.status_code}."
                            )

                        content_type_header = response.headers.get("content-type", "")
                        media_type = extract_media_type(content_type_header)
                        if media_type not in ALLOWED_CONTENT_TYPES:
                            raise FetchError(
                                f"Unsupported content type '{media_type or 'unknown'}'."
                            )

                        content_length = response.headers.get("content-length")
                        if content_length:
                            try:
                                declared_size = int(content_length)
                            except ValueError:
                                declared_size = 0
                            if declared_size > self.max_response_bytes:
                                raise FetchError("Response exceeds maximum allowed size.")

                        chunks: list[bytes] = []
                        total_bytes = 0
                        for chunk in response.iter_bytes():
                            total_bytes += len(chunk)
                            if total_bytes > self.max_response_bytes:
                                raise FetchError("Response exceeds maximum allowed size.")
                            chunks.append(chunk)

                        return FetchedPage(
                            url=current_url.split("#", 1)[0],
                            content=b"".join(chunks),
                            content_type=media_type,
                            encoding=_extract_charset(content_type_header),
                        )
                except (UnsafeURLError, FetchError):
                    raise
                except httpx.TimeoutException as exc:
                    raise FetchError("Request to source website timed out.") from exc
                except httpx.RequestError as exc:
                    raise FetchError("Failed to connect to source website.") from exc

        raise FetchError("Maximum redirect limit exceeded.")
