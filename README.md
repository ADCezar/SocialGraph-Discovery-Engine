# SocialGraph Discovery Engine

A modular, multi-platform **Social Graph Discovery, Filtering & Deduplication Control Center** built with **Python 3, SQLite (WAL), vanilla HTML5/CSS3/JS, and Docker**, featuring an interactive live demo deployable on GitHub Pages.

🌐 **Live Demo:** [https://adcezar.github.io/SocialGraph-Discovery-Engine/](https://adcezar.github.io/SocialGraph-Discovery-Engine/)

---

## Key Capabilities

- **Multi-Platform Official Connectors (Selectable in UI):**
  | Platform | Mode | Data Retrieved | Authentication |
  | :--- | :--- | :--- | :--- |
  | **X / Twitter** | Official API v2 / Demo | Profiles, bio, follower metrics & `following` edges | API v2 Bearer Token pool |
  | **YouTube** | Official Data API v3 / Demo | Channel profiles, subscriber metrics & featured channels | Google Cloud API Key pool |
  | **Instagram** | Business Discovery API / Export / Demo | Public Business/Creator profiles & bio mentions; official JSON export import | Meta Access Token + IG Business User ID |
  | **Bluesky** | Public AT Protocol (`bsky.app`) / Demo | Real profile metadata & live `getFollows` graph | **Zero keys required** |
  | **GitHub** | Official REST API / Demo | Developer profiles, bio/blog URLs & `following` graph | Optional PAT (60 req/hr free, 5k/hr with token) |

- **Parallel Workers & Configurable Request Pacing:** Launch **1–8 concurrent BFS workers** with adjustable min/max request intervals, **Start / Pause / Resume / Stop / New Search** lifecycle controls, and persistent frontier state in SQLite WAL.
- **Credential Slot Pool & Automatic Rotation:** Manage multiple local API tokens per platform (masked in UI/API as `****abcd`, stored strictly in gitignored `data/credentials.local.json`) with round-robin selection and automatic `429` rate-limit cooldown tracking.
- **Weighted Relevance Scoring & `Needs Review` Triage Queue:** Combine niche presets, Whitelist/Blacklist keywords, target domains, and follower thresholds. Profiles matching **ambiguous tokens or base+suffix variants** without strong whitelist confirmation are isolated in **Needs Review** for 1-click Approve/Reject and rule updates.
- **Atomic Deduplication & CSV/JSON Cleanup Utility:** `UNIQUE(run_id, platform, normalized_handle)` constraints eliminate duplicate writes across concurrent workers, while the built-in **Import & Deduplicate** tab normalizes URLs/handles from existing exports (including Instagram JSON exports) and neutralizes CSV formula injection.
- **Interactive Network Graph:** HTML5 Canvas visualization showing discovery depth, seed-to-neighbor edges, status color coding, pan/zoom, and click-to-inspect details.

---

## Architecture

```text
SocialGraph-Discovery-Engine/
├── app.py                      # CLI & HTTP server entrypoint
├── Dockerfile & docker-compose.yml
├── engine/
│   ├── models.py               # Run configs, profiles, and masked credential slots
│   ├── presets.py              # Niche presets & ambiguity token defaults
│   ├── scoring.py              # Handle normalization, scoring & suffix disambiguation
│   ├── credentials.py          # Thread-safe local credential pool + cooldown manager
│   ├── deduplicator.py         # CSV / JSON / IG-export parser & safe CSV exporter
│   └── runner.py               # Multi-worker BFS orchestrator (Pause/Resume/Stop)
├── connectors/                 # Base contract + X, YouTube, Instagram, Bluesky, GitHub & Demo
├── storage/db.py               # Thread-safe SQLite WAL repository
├── server/http_app.py          # Stdlib ThreadingHTTPServer REST API + static UI host
├── web/                        # Dashboard UI + client-side Live Demo fallback
├── docs/                       # Static GitHub Pages mirror of web/
└── tests/                      # Unit & HTTP integration test suite
```

---

## Quick Start

### Option A — Local Python (Zero external web-framework dependencies)

```bash
pip install -r requirements.txt
python app.py --host 127.0.0.1 --port 8080
```

Open `http://localhost:8080/` in your browser. Use **Bluesky (Live)** or any platform in **Demo Simulator** immediately with zero keys, or add official API tokens inside the **API Key Pool** tab.

### Option B — Docker Compose

```bash
docker compose up --build
```

Data persists locally in `./data` (`discovery.db` + `credentials.local.json`, both gitignored).

---

## API Endpoints Overview

- `GET /api/health` · `GET /api/meta` — Runtime health, supported platforms, and niche presets
- `POST /api/runs` · `GET /api/runs/<id>` — Create/start a run and inspect worker states
- `POST /api/runs/<id>/{start,pause,resume,stop}` — Lifecycle controls
- `GET /api/runs/<id>/profiles` · `POST /api/runs/<id>/profiles/<pid>/review` — Filter & triage profiles
- `GET /api/runs/<id>/graph` · `GET /api/runs/<id>/logs` · `GET /api/runs/<id>/export?format=csv|json`
- `GET/POST/DELETE /api/credentials` — Manage masked API key slots locally
- `POST /api/import-dedupe` — Parse, deduplicate, and score uploaded CSV/JSON exports

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```
