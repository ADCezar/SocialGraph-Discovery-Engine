# SocialGraph — OSINT Discovery & Relationship Workbench

A modular, multi-platform **Social Graph Discovery, Relationship Audit, Filtering & Deduplication Workbench** styled in a **Vercel Minimalist Dark × OSINT** aesthetic and built with **Python 3, SQLite (WAL), vanilla HTML5/CSS3/JS, and Docker**, including a full client-side Live Demo on GitHub Pages.

🌐 **Live Demo:** [https://adcezar.github.io/SocialGraph-Discovery-Engine/](https://adcezar.github.io/SocialGraph-Discovery-Engine/)

---

## Core Modules

### 1. Multi-Platform Graph Discovery
| Platform | Mode | Data Retrieved | Authentication |
| :--- | :--- | :--- | :--- |
| **X / Twitter** | Official API v2 / Demo | Profiles, bio, follower metrics & `following` edges | API v2 Bearer Token vault |
| **YouTube** | Official Data API v3 / Demo | Channel profiles, subscriber metrics & featured channels | Google Cloud API Key vault |
| **Instagram** | Business Discovery / Export / Demo | Public Business/Creator profiles & bio mentions; official JSON export diff | Meta Access Token + IG Business User ID |
| **Bluesky** | Public AT Protocol (`bsky.app`) / Demo | Real profile metadata & live `getFollows` / `getFollowers` | **Zero keys required** |
| **GitHub** | Official REST API / Demo | Developer profiles, bio/blog URLs, `following` & `followers` | Optional PAT (60 req/hr free, 5k/hr with token) |

### 2. Relationship Audit (Followers vs. Following)
Compare **Followers** vs. **Following** to inspect asymmetric relationships:
- **Export Diff Mode:** Upload or paste official Instagram exports (`followers_1.json` + `following.json` — supporting both legacy `string_list_data.value` and modern `title` schemas), CSVs, or plain `@handle` lists.
- **Live Handle Mode:** Audit public handles directly on **Bluesky**, **GitHub**, or across any platform in **Demo Simulator** mode.
- Computes **Not Following Back**, **Fans Only**, **Mutuals**, **Follow-Back Ratio (%)**, **Ignore / Whitelist** rules, and **Historical Snapshot Diffing** to detect recent unfollowers.

### 3. Scoring, Triage Queue & Deduplication
- **Parallel BFS Workers (1–8 threads):** Adjustable request interval (`min` / `max`), **Start / Pause / Resume / Stop / Reset**, and durable frontier state in SQLite WAL.
- **Triage Queue (`Needs Review`):** Isolates borderline profiles and **unisex names / `base + suffix` variants** with fewer than 2 whitelist signals for 1-click analyst triage (`Approve`, `Reject`, `+ Whitelist`, `+ Blacklist`).
- **Atomic Deduplication & Batch Cleaner:** `UNIQUE(run_id, platform, normalized_handle)` in SQLite plus a standalone CSV/JSON batch deduplicator with formula-injection protection.
- **Interactive Graph Topology:** HTML5 Canvas spatial view with zoom, pan, hover telemetry, and click-to-inspect entity dossier.

---

## Quick Start

### Local Python (Zero external web-framework dependencies)

```bash
pip install -r requirements.txt
python app.py --host 127.0.0.1 --port 8080
```

Open `http://localhost:8080/` in your browser. Use **Bluesky (Live)**, **GitHub**, or any platform in **Demo** mode immediately, or register API tokens locally inside the **Credential Vault**.

### Docker Compose

```bash
docker compose up --build
```

---

## API Overview

- `GET /api/health` · `GET /api/meta` — Runtime health, supported platforms, and niche presets
- `POST /api/runs` · `POST /api/runs/<id>/{start,pause,resume,stop}` — Multi-worker run orchestration
- `GET /api/runs/<id>/profiles` · `POST /api/runs/<id>/profiles/<pid>/review` — Query & triage entities
- `GET /api/runs/<id>/graph` · `GET /api/runs/<id>/logs` · `GET /api/runs/<id>/export?format=csv|json`
- `POST /api/audit/compare` · `POST /api/audit/live` · `GET/POST/DELETE /api/audit/snapshots` — Followers vs. Following engine & snapshots
- `GET/POST/DELETE /api/credentials` — Local masked API credential vault (`••••abcd`)
- `POST /api/import-dedupe` — Batch CSV/JSON normalize, deduplicate & score

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```
