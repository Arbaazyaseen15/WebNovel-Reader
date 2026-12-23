# WebNovel Reader — Development Plan

This document tracks project state across phases so work can pause and resume cleanly without losing context.

## Current State

- **Active Phase:** Phase 5 — Full Integration, Security Testing, and Performance Improvements
- **Status:** Complete (all core phases 0–5 verified; Phase 6 remains out of scope for initial build)
- **Last Updated:** 2026-12-23
- **Environment Verified:**
  - Python `3.12.2`
  - Node.js `v20.11.1`
  - npm `10.5.0`
  - Git `2.38.0.windows.1`

---

## Phase 0: Project Foundation and Environment

### Goals
- Inspect workspace and installed runtimes.
- Create `webnovel-reader/` foundation (`backend/`, `frontend/`, `data/`, `docs/`).
- Set up project-local Python `.venv` and install FastAPI + test dependencies.
- Initialize React + Vite 6 + Tailwind CSS v4 + React Router frontend.
- Configure Git and `.gitignore`.
- Implement `GET /api/health` with Pydantic config validation, strict local CORS, and safe error handling.
- Implement basic Home Page showing live backend connectivity.
- Add initial `pytest` and `vitest` tests and verify both services run locally.
- Document setup, startup, and security decisions.

### Decisions Made
- **Vite 6** selected instead of Vite 7 because local Node.js is `v20.11.1` (Vite 7 requires Node `20.19+`).
- **Tailwind CSS v4** integrated via `@tailwindcss/vite`.
- **Single root `.venv`** at `webnovel-reader/.venv` to keep Python dependencies strictly project-local.
- **Deferred stubs:** Scraper, database, reader, and progress modules are intentionally not created until their assigned phases.
- **Dev proxy:** Vite proxies `/api` to `http://127.0.0.1:8000` while FastAPI also enforces explicit local CORS origins.

### Verification Checklist
- [x] Workspace inspected & tool versions recorded
- [x] `.venv` created and backend dependencies installed
- [x] Frontend dependencies installed
- [x] Git repository initialized (`main` branch, `.gitignore` verified)
- [x] Backend tests passing (`pytest` — 5 passed, 1 Starlette deprecation warning on `httpx` test client)
- [x] Frontend tests passing (`vitest` — 2 passed, React Router v7 future flag notices)
- [x] Frontend production build passing (`vite build`)
- [x] Backend + frontend verified running locally together (direct health check + Vite `/api/health` proxy returned HTTP 200)

### Known Minor Notes / Outstanding Issues
- `npm install` reported `10 vulnerabilities (4 moderate, 3 high, 3 critical)` in the dependency tree (not yet triaged; recommended to inspect with `npm audit` before Phase 5 or future releases).
- FastAPI's `TestClient` emits a `StarletteDeprecationWarning` recommending `httpx2`; `httpx` was kept because it is explicitly in the project stack and all tests pass.
- React Router v6 logs two v7 future-flag notices in test output (`v7_startTransition`, `v7_relativeSplatPath`).
- Initial Git commit has not been created yet so you can review files first if desired.

---

## Phase 1: Scraping Architecture and First Supported Website *(Complete)*
- Initial target `https://novelfull.com/the-mirror-legacy.html` returned **HTTP 403** Cloudflare anti-bot challenge; skipped without attempting bypass.
- User selected **Project Gutenberg** (`https://www.gutenberg.org/ebooks/1342` — *Pride and Prejudice*) as the first supported publicly accessible website.
- Implemented `backend/app/core/security.py` with SSRF protection (scheme/port/credential/whitespace validation, domain allowlist, DNS resolution checking all returned IPs, IPv4-mapped IPv6 handling, pinned-IP DNS-rebinding mitigation with `Host` + TLS `sni_hostname`, manual redirect validation up to `max_redirects`, strict timeouts, streaming response size cap, `Content-Type` allowlist).
- Implemented modular scraper interface (`scrapers/base.py`), adapter registry (`scrapers/registry.py`), Pydantic schemas (`schemas/scrape.py`), and `GutenbergAdapter` (`scrapers/sites/gutenberg.py`) supporting both novel homepage URLs (`/ebooks/<id>`) and direct chapter URLs (`...html#<anchor>`).
- Handled real Gutenberg HTML quirks discovered during live inspection: decorative `.caption` stripping in chapter headings, smashed headings like `CHAPTERXXVII.`/`CHAPTERXXVIII.`, drop-cap `<img alt="...">` preservation inside `.letra` spans, `.pagenum` removal, and `pg-header`/`pg-footer` exclusion.
- Exposed Phase 1 API endpoints (`GET /api/supported-sites`, `POST /api/scrape/inspect`, `POST /api/scrape/chapter`) with clean HTTP error mapping (`400`/`404`/`422`/`502`).
- Connected minimal Phase 1 live preview UI on `HomePage.jsx` (URL submission, metadata + chapter directory, clickable plain-text chapter view, safe React text rendering — no SQLite persistence or reader settings yet).
- Added offline HTML fixture tests and SSRF/API test suites (`test_security.py`, `test_gutenberg_adapter.py`, `test_scrape_api.py`).

### Verification Checklist
- [x] `beautifulsoup4` installed in `.venv` and added (along with `httpx`) to `backend/requirements.txt`
- [x] Live verification of `SafeHttpFetcher` + `GutenbergAdapter` against `https://www.gutenberg.org/ebooks/1342` (all 61 chapters discovered, drop-caps preserved, footer excluded)
- [x] Backend tests passing (`pytest` — 54 passed, 1 Starlette `httpx2` deprecation warning)
- [x] Frontend tests passing (`vitest` — 4 passed)
- [x] Frontend production build passing (`vite build`)
- [x] Live end-to-end API smoke test verified (`POST /api/scrape/inspect`: novel homepage → 200 / 61 chapters, direct chapter URL → 200 / `MR. BENNET...`, unsupported site → 422, SSRF `127.0.0.1` → 400)

## Phase 2: Database, Library, and Chapter Caching *(Complete)*
- Installed `sqlalchemy>=2.0,<3.0` (`sqlalchemy-2.1.10`) in `.venv` and added it to `backend/requirements.txt`.
- Created `backend/app/database/connection.py` (SQLite engine under `data/webnovel_reader.db`, `PRAGMA foreign_keys=ON`, `WAL` mode for file DBs, `StaticPool` for `:memory:` tests).
- Created `backend/app/database/models.py` with `Novel`, `Chapter`, and `ReadingProgress` ORM models, foreign keys with `ON DELETE CASCADE`, indexes, and uniqueness constraints (`uq_chapters_novel_source_url`, unique `source_url`, unique `reading_progress.novel_id`).
- Alembic migrations are deferred until an existing schema requires alteration (initial v1 tables are created cleanly with `Base.metadata.create_all`).
- Built modular services:
  - `cache_service.py`: UTC-safe cache freshness/expiry helpers with configurable `CACHE_TTL_HOURS` (default `168`h / 7 days) and non-destructive expiry.
  - `chapter_service.py`: cache-first retrieval (`from_cache`, manual `?refresh=true`, expired-cache offline fallback with `cache_stale=True`, prev/next chapter navigation IDs).
  - `novel_service.py`: add novel homepage URL or direct chapter URL, list library with chapter/cached counts, view directory with cache badges, refresh chapter listing without wiping cached text, delete novel with cascade cleanup.
- Exposed API routers: `api/novels.py` and `api/chapters.py` (Phase 1 `/api/scrape/*` endpoints kept intact).
- Wired React Router pages: `HomePage.jsx` (Local Library grid + add/remove), `NovelPage.jsx` (directory + cached badges + refresh), `ChapterPreviewPage.jsx` (safe plain-text display + cache status badge + refresh + prev/next navigation).

### Verification Checklist
- [x] Backend tests passing (`pytest` — 63 passed, 1 Starlette `httpx2` deprecation warning)
- [x] Frontend tests passing (`vitest` — 4 passed, `window.scrollTo` stubbed cleanly in `setupTests.js`)
- [x] Frontend production build passing (`vite build`)
- [x] Live SQLite persistence & cache hit smoke test verified against `https://www.gutenberg.org/ebooks/1342` (first read `from_cache=False`, second read `from_cache=True`, delete cascaded cleanly)

## Phase 3: Reader Interface and Reader Settings *(Complete)*
- Built modular reader and settings architecture under `frontend/src/features/`:
  - `settings/readerSettings.js`: Light, Sepia, and Dark palettes; 4 font families (`Serif`, `Book`, `Sans`, `Mono`); font size bounds (`14px`–`30px`); line spacing bounds (`1.4`–`2.2`); alignment (`Left`/`Justify`); reading margin presets (`Narrow`/`Medium`/`Wide`).
  - `settings/useReaderSettings.js`: Clean React state hook (ready for LocalStorage persistence in Phase 4) with zero API refetches when settings change.
  - `settings/ReaderSettingsPanel.jsx`: Compact floating settings panel with theme swatches, font picker, font size slider + `A-`/`A+`, line spacing slider, alignment & margin controls, Reset button, and shortcut legend.
  - `reader/ChapterDrawer.jsx`: Slide-over Table of Contents drawer highlighting the active chapter and showing `Cached` badges.
  - `reader/ReaderToolbar.jsx`: Compact sticky toolbar with back link, title, cache status chip, Chapters drawer toggle, `Aa` settings toggle, Fullscreen toggle, and Refresh button.
  - `reader/ReaderPage.jsx`: Distraction-free reading view with continuous vertical scrolling, safe React text rendering (no raw HTML injection), Previous/Next navigation, responsive mobile layout, fullscreen API integration, and keyboard shortcuts (`ArrowLeft`/`ArrowRight`, `S`, `C`, `F`, `Escape`, ignored while typing in inputs).
- Removed superseded `ChapterPreviewPage.jsx` and wired `ReaderPage` to `/novels/:novelId/chapters/:chapterId`.
- Backend unchanged (Phase 2 endpoints already supply all required chapter and directory data).

### Verification Checklist
- [x] Frontend tests passing (`vitest` — 8 passed across `App.test.jsx` and `ReaderPage.test.jsx`)
- [x] Verified zero extra chapter API fetches when switching themes/typography/layout
- [x] Verified keyboard shortcuts, chapter drawer, safe text rendering, and fullscreen toggle
- [x] Frontend production build passing (`vite build`)

## Phase 4: Reading Progress and LocalStorage Integration *(Complete)*
- Added SQLite reading progress backend:
  - `backend/app/schemas/progress.py` (`SaveProgressRequest`, `ReadingProgressResponse` with Pydantic bounds validation).
  - `backend/app/services/progress_service.py` (recent progress ordering, per-novel lookup, upsert with cross-novel chapter ownership check).
  - `backend/app/api/progress.py` (`GET /api/progress`, `GET /api/progress/{novel_id}`, `PUT /api/progress/{novel_id}`) mounted in `main.py`.
- Added safe LocalStorage persistence in `useReaderSettings.js` (`webnovel_reader.settings.v1`) with strict sanitization and graceful fallback for corrupted JSON or restricted storage.
- Added `frontend/src/hooks/useReadingProgress.js` for debounced (`600ms`) scroll tracking, initial chapter-open seeding, pending-save flush on unmount, and automatic scroll restoration when reopening a saved chapter (guarded so pre-restore scroll events cannot overwrite saved offset).
- Added completion percentage chip to `ReaderToolbar.jsx`, **Continue Reading** hero card & **Recently Read** list to `HomePage.jsx`, and **Resume** button + `Last read` badge to `NovelPage.jsx`.
- Added `backend/tests/test_progress_api.py` and expanded `App.test.jsx` + `ReaderPage.test.jsx`.

### Verification Checklist
- [x] Backend tests passing (`pytest` — 65 passed, 1 Starlette `httpx2` deprecation warning)
- [x] Frontend tests passing (`vitest` — 11 passed across `App.test.jsx` and `ReaderPage.test.jsx`) & production build (`vite build`)

## Phase 5: Full Integration, Security Testing, and Performance *(Complete)*
- Hardened `backend/app/core/security.py` to reject obfuscated IPv4 notations (`2130706433`, `0x7f000001`, `0177.0.0.1`, `127.1`) and backslash URL confusion (`\`), and added explicit test coverage for protocol-relative redirect blocking (`//evil.example`).
- Added HTTP security headers middleware in `backend/app/main.py` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`).
- Eliminated the N+1 `COUNT()` query pattern in `novel_service.list_novels()` by aggregating `chapter_count` and `cached_count` in a single `LEFT OUTER JOIN` + `GROUP BY` query.
- Opted into React Router v7 future flags (`v7_startTransition`, `v7_relativeSplatPath`) in `main.jsx` and test routers, eliminating all frontend test warnings.
- Triaged `npm audit --omit=dev` (2 advisories in `react-router` / `react-router-dom` v6.x requiring breaking v7 upgrade; documented in `docs/SECURITY.md`).

### Verification Checklist
- [x] Backend tests passing (`pytest` — 70 passed, 1 Starlette `httpx2` deprecation warning)
- [x] Frontend tests passing (`vitest` — 11 passed, 0 warnings)
- [x] Frontend production build passing (`vite build` — clean)
- [x] Live full-stack integration test passed (all 10 checks via Vite proxy `127.0.0.1:5173` → FastAPI `127.0.0.1:8000` → temp SQLite → live `gutenberg.org`)

## Phase 6: Future Enhancements *(Out of Scope for Initial Build)*
- Independent services for translation, OCR, TTS, AI summarization, vocabulary extraction, and enhanced offline reading.
