# Security Architecture & Decisions

WebNovel Reader is designed as a **local-first** application, but strict security boundaries remain mandatory because it fetches and parses untrusted HTML from external websites.

## Implemented in Phase 0

1. **Local-only network binding** — Backend defaults to `127.0.0.1:8000`; frontend dev server binds to `127.0.0.1:5173`.
2. **Strict CORS policy** — Explicit local origins only; wildcard `*` rejected by Pydantic validation; `allow_credentials=False`.
3. **Input & configuration validation** — Pydantic models validate runtime settings, request payloads, and API responses.
4. **Safe error handling** — Unhandled exceptions return a generic HTTP 500 JSON message without stack traces. Interactive docs disabled outside `development`/`debug` mode.
5. **Project hygiene** — `.gitignore` excludes `.venv/`, `.env*`, SQLite files, caches, and runtime `data/` contents.

## Implemented in Phase 1

1. **SSRF-safe outbound HTTP fetching (`backend/app/core/security.py`)**
   - Only `http` and `https` schemes allowed; rejects `file://`, `ftp://`, `javascript:`, control characters/whitespace, and URLs with embedded credentials (`user:pass@host`).
   - Strict port enforcement (`80` for `http`, `443` for `https`).
   - Hostname allowlist enforced (`gutenberg.org`, `www.gutenberg.org` initially).
   - Rejects `localhost`, `*.localhost`, `*.local`, and any raw or DNS-resolved private, loopback, link-local, multicast, reserved, unspecified, or IPv4-mapped IPv6 address. If DNS returns mixed public + private IPs, the request is blocked.
   - **DNS rebinding mitigation**: Resolves hostname once per hop, validates all returned IPs, then connects directly to the validated IP while preserving the original `Host` header and TLS `sni_hostname` (TLS certificate verification remains enabled).
   - **Redirect safety**: `follow_redirects=False` on `httpx.Client`; follows redirects manually up to `max_redirects` (default `5`), re-running full URL, allowlist, and DNS/IP validation on every hop.
   - **Resource limits**: Connect timeout (`5s`), read timeout (`15s`), streaming response byte cap (`5 MB` default), and `Content-Length` pre-check.
   - **Content-Type allowlist**: Accepts only `text/html` and `application/xhtml+xml`.
2. **Safe HTML parsing & frontend rendering**
   - Scraper strips `<script>`, `<style>`, `<noscript>`, `<iframe>`, `<object>`, `<embed>`, `<svg>`, Gutenberg boilerplate headers/footers, and page number tags.
   - Cover image URLs extracted from metadata are re-validated against allowed schemes and domains.
   - API returns clean plain-text `paragraphs: list[str]` and `content: str` (never raw HTML).
   - React renders chapter paragraphs strictly as text nodes — never via `dangerouslySetInnerHTML`.
3. **Anti-bot compliance**
   - Sites gated behind anti-bot/CAPTCHA challenges (such as `novelfull.com`, which returned HTTP 403 Cloudflare challenge during initial evaluation) are rejected/skipped rather than bypassed.

## Implemented in Phase 2

- **Parameterized ORM queries**: All SQLite reads/writes go through SQLAlchemy 2.x ORM/Core bindings (no string-interpolated SQL).
- **Relational integrity**: SQLite `PRAGMA foreign_keys=ON` is enforced on every connection with `ON DELETE CASCADE` and uniqueness constraints preventing duplicate novels/chapters.
- **Safe offline fallback**: Expired cached content is preserved non-destructively and never overwritten by error responses.

## Implemented in Phase 5

- **Obfuscated IP & URL confusion blocking**: `security.py` detects non-canonical IPv4 literals (`2130706433`, `0x7f000001`, `0177.0.0.1`, `127.1`) via `socket.inet_aton` and rejects backslashes (`\`) in URLs before parsing or DNS resolution.
- **Protocol-relative redirect coverage**: Verified `//evil.example/payload` redirects are resolved and blocked by the domain allowlist.
- **HTTP security response headers**: FastAPI middleware attaches `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: no-referrer` to all API responses.
- **Dependency audit triage (`npm audit --omit=dev`)**:
  - 2 production advisories flagged in `react-router` / `react-router-dom` v6.x (SSR hydration deserialization / open-redirect bypass / ReDoS advisories). Our app is a client-only SPA without SSR hydration and uses only static internal numeric routes. Resolving them requires a breaking major upgrade to `react-router-dom@7.x`, tracked as a follow-up upgrade.
  - Remaining npm audit advisories are in dev/test-only dependencies (`vitest`/build tooling).
