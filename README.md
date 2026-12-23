# WebNovel Reader

A **local-first, full-stack webnovel reader** built with React, Vite, Tailwind CSS, FastAPI, SQLAlchemy, and SQLite. It extracts publicly accessible books/chapters through a modular, SSRF-hardened scraping engine, caches clean text locally, persists reading progress across sessions, and renders chapters in a distraction-free, customizable ebook reader.

> **Privacy & Cost:** Runs entirely on `127.0.0.1` with zero cloud hosting, external databases, user accounts, or paid services.

---

## Key Highlights

- **Modular Adapter Scraping Engine:** Clean `BaseScraperAdapter` contract and `ScraperRegistry` so new websites can be plugged in independently with offline HTML-fixture unit tests.
- **Defense-in-Depth Security (SSRF-Hardened):** Custom `SafeHttpFetcher` enforcing scheme/port allowlists, obfuscated-IPv4/backslash rejection, DNS resolution checks (including IPv4-mapped IPv6), pinned-IP connections with TLS SNI preservation (DNS rebinding mitigation), manual per-hop redirect validation, streaming byte caps, strict `Content-Type` checking, and security response headers.
- **Local Library & Non-Destructive Caching:** SQLite source of truth via SQLAlchemy with `PRAGMA foreign_keys=ON`, `WAL` mode, cache-first chapter retrieval, configurable TTL (`CACHE_TTL_HOURS`), manual refresh, and automatic fallback to preserved stale cache if an upstream fetch fails.
- **Distraction-Free Ebook Reader:** Light / Sepia / Dark themes, 4 font families (`Serif`, `Book`, `Sans`, `Mono`), dynamic font size (`14px`–`30px`), line spacing (`1.4`–`2.2`), alignment (`Left` / `Justify`), reading margin presets, Table of Contents drawer, fullscreen mode, responsive layout, and keyboard shortcuts — **zero chapter API reloads** when adjusting appearance.
- **Reading Progress & Preferences:** Debounced (`600ms`) scroll tracking persisted in SQLite (`Continue Reading`, `Recently Read`, exact scroll restoration on reopen) paired with validated `LocalStorage` persistence for reader typography and themes.
- **XSS-Safe Rendering:** Extracted chapter text is stripped of scripts/boilerplate on the backend and rendered strictly as plain React text nodes (never via `dangerouslySetInnerHTML`).
- **Automated Test Coverage:** **70** backend `pytest` tests + **11** frontend `vitest` / React Testing Library tests + live end-to-end integration test covering the full Vite proxy → FastAPI → SQLite → Project Gutenberg flow.

---

## How It Works (Application Flow)

```mermaid
flowchart LR
    U["User enters novel or chapter URL"] --> FE["React + Vite Frontend (127.0.0.1:5173)"]
    FE -- "Vite /api proxy" --> API["FastAPI Backend (127.0.0.1:8000)"]
    API --> REG["ScraperRegistry"]
    REG -- "Match domain" --> AD["Site Adapter (e.g., GutenbergAdapter)"]
    AD --> SEC["SafeHttpFetcher (SSRF, DNS-pin, redirect & MIME checks)"]
    SEC -- "Validated HTTPS GET" --> WEB["Public Website (gutenberg.org)"]
    WEB -- "Raw HTML" --> AD
    AD -- "Clean plain-text paragraphs" --> SVC["Novel & Chapter Services"]
    SVC <--> DB[("SQLite (data/webnovel_reader.db)")]
    API -- "JSON (never raw HTML)" --> FE
    FE <--> LS[("LocalStorage (reader preferences)")]
```

### End-to-End Working Flow

1. **Add a Novel or Chapter URL** (`POST /api/novels`)
   - **Novel homepage URL** (e.g., `https://www.gutenberg.org/ebooks/1342`): Validates URL → fetches metadata and full chapter list → saves `Novel` and ordered `Chapter` rows in SQLite → opens the chapter directory (`/novels/:novelId`).
   - **Direct chapter URL** (e.g., `https://www.gutenberg.org/cache/epub/1342/pg1342-images.html#CHAPTER_II`): Validates URL → extracts chapter text and book metadata → creates or reuses the parent `Novel` record (no duplicates) → caches the chapter → opens the reader directly.
   - **Unrecognized or unsafe URLs:** Rejected cleanly with HTTP `400` (SSRF/unsafe URL) or `422` (unsupported domain).
2. **Cache-First Chapter Reading** (`GET /api/chapters/{chapter_id}`)
   - Checks SQLite first: if cached text exists and is within `CACHE_TTL_HOURS` (default 7 days), it is served instantly with **zero outbound HTTP calls** (`from_cache: true`).
   - If missing, expired, or `?refresh=true`, fetches live via `SafeHttpFetcher`, strips HTML boilerplate/scripts, preserves drop-cap letters, saves to SQLite, and returns clean plain-text paragraphs.
   - If an expired chapter fails to refresh upstream, the existing cached text is preserved and returned with `cache_stale: true`.
3. **Customize & Read** (`/novels/:novelId/chapters/:chapterId`)
   - Reader settings apply immediately via React state and persist in `LocalStorage` (`webnovel_reader.settings.v1`) with strict sanitization and corruption recovery.
4. **Track & Resume Progress** (`PUT /api/progress/{novel_id}`)
   - Opening a chapter restores its saved `scroll_offset` (guarded against premature overwrite).
   - Scrolling updates completion percentage locally and writes to SQLite on a `600ms` debounce (flushing pending updates on unmount).
   - Home Page surfaces **Continue Reading**, **Recently Read**, and **Local Library** with chapter/cache counts.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, Vite 6, JavaScript (JSX), Tailwind CSS v4 (`@tailwindcss/vite`), React Router v6, LocalStorage API |
| **Backend** | Python 3.12+, FastAPI, Uvicorn, Pydantic v2, HTTPX, BeautifulSoup4 |
| **Database** | SQLAlchemy 2.x, SQLite (`PRAGMA foreign_keys=ON`, `WAL` mode) |
| **Testing** | Pytest, FastAPI TestClient, Vitest, React Testing Library, jsdom |

---

## Project Structure

```text
webnovel-reader/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app factory, CORS, security headers, error handler
│   │   ├── api/
│   │   │   ├── health.py            # GET /api/health
│   │   │   ├── scrape.py            # GET /api/supported-sites, POST /api/scrape/*
│   │   │   ├── novels.py            # Library CRUD & chapter directory refresh
│   │   │   ├── chapters.py          # Cache-first chapter retrieval
│   │   │   └── progress.py          # Reading progress endpoints
│   │   ├── core/
│   │   │   ├── config.py            # Pydantic runtime settings & limits
│   │   │   └── security.py          # SSRF-safe URL validator & SafeHttpFetcher
│   │   ├── database/
│   │   │   ├── connection.py        # SQLAlchemy engine, SQLite pragmas, session factory
│   │   │   └── models.py            # Novel, Chapter, ReadingProgress ORM models
│   │   ├── schemas/                 # Pydantic request/response DTOs
│   │   ├── services/
│   │   │   ├── cache_service.py     # Cache freshness & non-destructive expiry
│   │   │   ├── novel_service.py     # Library operations (single GROUP BY aggregate query)
│   │   │   ├── chapter_service.py   # Cache-first fetching & neighbor navigation
│   │   │   └── progress_service.py  # Progress upsert & ownership validation
│   │   └── scrapers/
│   │       ├── base.py              # BaseScraperAdapter abstract interface
│   │       ├── registry.py          # Adapter registry & domain allowlist
│   │       └── sites/
│   │           └── gutenberg.py     # Project Gutenberg adapter
│   ├── tests/                       # 70 unit & API tests + offline HTML fixtures
│   ├── pytest.ini
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/
│   │   ├── components/Header.jsx
│   │   ├── pages/
│   │   │   ├── HomePage.jsx         # URL input, Continue Reading, Recently Read, Library
│   │   │   └── NovelPage.jsx        # Novel metadata, Resume, Refresh, chapter list
│   │   ├── features/
│   │   │   ├── reader/              # ReaderPage, ReaderToolbar, ChapterDrawer
│   │   │   └── settings/            # Themes, font configs, useReaderSettings, SettingsPanel
│   │   ├── hooks/useReadingProgress.js
│   │   ├── services/api.js
│   │   ├── App.jsx
│   │   └── main.jsx
│   ├── package.json
│   └── vite.config.js               # Vite 6 + Tailwind v4 + /api dev proxy + Vitest
├── data/                            # Local SQLite database (gitignored)
├── docs/SECURITY.md                 # Detailed security controls & npm audit triage
├── .env.example
├── DEVELOPMENT_PLAN.md              # Phased build log (Phases 0–6)
└── README.md
```

---

## Currently Supported Websites

| Site | Domains | Example URLs |
| --- | --- | --- |
| **Project Gutenberg** | `gutenberg.org`, `www.gutenberg.org` | Novel: `https://www.gutenberg.org/ebooks/1342`<br>Chapter: `https://www.gutenberg.org/cache/epub/1342/pg1342-images.html#CHAPTER_II` |

> Sites gated behind anti-bot/CAPTCHA challenges (e.g., `novelfull.com`, which returned an HTTP 403 Cloudflare challenge during evaluation) are intentionally **not** bypassed or scraped.

---

## Running Locally

### Prerequisites

- **Python** `3.12+`
- **Node.js** `20.11+` *(uses Vite 6 for compatibility with Node `20.11.1`)*
- **npm** `10+`
- **Git**

### 1. Clone & Install

```bash
git clone https://github.com/Arbaazyaseen15/WebNovel-Reader.git
cd WebNovel-Reader
```

**Backend (PowerShell on Windows):**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

*(macOS / Linux):*
```bash
python3 -m venv .venv
./.venv/bin/python -m pip install -r backend/requirements-dev.txt
```

**Frontend:**
```bash
cd frontend
npm install
cd ..
```

### 2. Start Both Services

Open **two terminals** from the project root (`WebNovel-Reader/`):

**Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`):**
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
- Health check: `http://127.0.0.1:8000/api/health`
- Interactive OpenAPI docs (development mode only): `http://127.0.0.1:8000/api/docs`

**Terminal 2 — React + Vite Frontend (`http://127.0.0.1:5173`):**
```powershell
cd frontend
npm run dev
```
Open **`http://127.0.0.1:5173`** in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

### 3. Configuration (Optional)

All defaults work out of the box without a `.env` file. See [.env.example](./.env.example) for overridable settings:

| Variable | Default | Purpose |
| --- | --- | --- |
| `BACKEND_HOST` / `BACKEND_PORT` | `127.0.0.1` / `8000` | Local-only API bind address |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Explicit allowed origins (wildcards rejected) |
| `DATABASE_URL` | `sqlite:///.../data/webnovel_reader.db` | SQLite database location |
| `CACHE_TTL_HOURS` | `168` (7 days) | Chapter cache expiry window (non-destructive) |
| `MAX_RESPONSE_BYTES` | `5242880` (5 MB) | Max outbound HTML download size |
| `MAX_REDIRECTS` | `5` | Max validated redirect hops |

---

## Running Automated Tests

**Backend (`pytest` — 70 tests):**
```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest
```

**Frontend (`vitest` — 11 tests) & production build:**
```powershell
cd frontend
npm test
npm run build
```

---

## API Reference

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service readiness check |
| `GET` | `/api/supported-sites` | List registered scraper adapters and example URLs |
| `GET` | `/api/novels` | List saved novels with aggregated chapter & cached counts |
| `POST` | `/api/novels` | Save a novel homepage URL or direct chapter URL (`{"url": "..."}`) |
| `GET` | `/api/novels/{novel_id}` | Get novel metadata and ordered chapter directory with cache status |
| `POST` | `/api/novels/{novel_id}/refresh` | Re-scan chapter list without duplicating rows or wiping cached text |
| `DELETE` | `/api/novels/{novel_id}` | Delete a novel and cascade-delete chapters & reading progress |
| `GET` | `/api/chapters/{chapter_id}` | Retrieve chapter text cache-first (`?refresh=true` forces live fetch) |
| `GET` | `/api/progress` | Recently read novels ordered by last-read timestamp |
| `GET` | `/api/progress/{novel_id}` | Saved reading position for a novel |
| `PUT` | `/api/progress/{novel_id}` | Upsert `chapter_id`, `scroll_offset`, and `completion_percentage` |
| `POST` | `/api/scrape/inspect` | Stateless URL inspection (without persisting to DB) |
| `POST` | `/api/scrape/chapter` | Stateless chapter text extraction |

---

## Reader Keyboard Shortcuts

| Key | Action |
| --- | --- |
| `←` / `→` | Previous / Next chapter |
| `S` | Toggle reading settings panel |
| `C` | Toggle chapter directory drawer |
| `F` | Toggle fullscreen reading |
| `Esc` | Close open panels or drawers |

*(Shortcuts are automatically ignored while typing inside form inputs.)*

---

## Security Highlights

See [docs/SECURITY.md](./docs/SECURITY.md) for the complete security architecture and `npm audit` triage:
- Loopback-only binding (`127.0.0.1`), explicit CORS allowlist (wildcard `*` rejected), and security response headers (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`).
- Strict SSRF protections: HTTP/HTTPS only, ports `80`/`443` only, embedded credential & backslash rejection, obfuscated IPv4 literal detection (`2130706433`, `0x7f000001`, `0177.0.0.1`, `127.1`), DNS-resolved IP verification, pinned-IP DNS-rebinding mitigation with TLS SNI preservation, and per-hop redirect validation.
- Generic HTTP 500 error responses (internal tracebacks never leaked).
- Strict separation between scraped HTML and React DOM (plain-text nodes only).

---

## Roadmap & Future Extensions

Phases 0–5 are complete and verified (see [DEVELOPMENT_PLAN.md](./DEVELOPMENT_PLAN.md)). Planned future extensions (independent services decoupled from the scraping engine):
- Upgrade `react-router-dom` v6 → v7 (clears the 2 SSR/open-redirect audit advisories noted in `docs/SECURITY.md`).
- Additional publicly accessible site adapters (added one at a time with offline fixture tests).
- Chapter translation, text-to-speech (TTS), OCR, AI-assisted chapter summarization, vocabulary extraction, and offline EPUB export.
