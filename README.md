# SocialGraph — OSINT Discovery & Relationship Workbench

A modular, multi-platform **Social Graph Discovery, Relationship Audit, Scoring & Deduplication Workbench** styled in a **Vercel Minimalist Dark × OSINT** aesthetic and built with **Python 3, SQLite (WAL), vanilla HTML5/CSS3/JS, and Docker**, including a full client-side Live Demo deployable directly on GitHub Pages.

🌐 **Live Demo:** [https://adcezar.github.io/SocialGraph-Discovery-Engine/](https://adcezar.github.io/SocialGraph-Discovery-Engine/)

> **Design & Compliance Philosophy:** Built strictly around **official REST/Graph APIs** and user-provided **official data exports** (no cookie hijacking, headless browser automation, or anti-bot evasion). Every sensitive API token stays strictly local and is masked across both UI and HTTP responses.

---

## Interface Showcase

| Telemetry & Mission Control Deck | Analyst Triage Queue (Bulk Approve & Sort) |
| :---: | :---: |
| ![Telemetry & Mission Control Deck](assets/screenshots/01-telemetry-mission-control.png) | ![Analyst Triage Queue](assets/screenshots/02-triage-queue.png) |
| **Interactive Graph Topology** | **Relationship Audit (Followers vs. Following)** |
| ![Graph Topology](assets/screenshots/03-graph-topology.png) | ![Relationship Audit](assets/screenshots/04-relationship-audit.png) |

---

## Key Capabilities

### 1. Mission Control Deck & Multi-Platform Discovery (`Live API` & `Demo Mode`)
- **Prominent Mission Control Bar:** Dedicated sticky command bar + action deck featuring **`Live API | Demo Mode`** execution switching, live run telemetry summary (`Preset · workers · depth · max entities`), **Run History switcher** to reload any previous SQLite run, and high-visibility **`Configure Run`**, **`Start Discovery`**, **`Pause` / `Resume`**, **`Stop`**, and **`Reset`** controls.
- **Zero-Surprise Live Default:** Opens in **`Live API`** mode with an adaptive guidance banner prompting when keys are needed (`Add API Key`) or offering one-click **`Try Demo Mode`** for offline testing.

| Platform | Connector | Data Retrieved | Live Authentication |
| :--- | :--- | :--- | :--- |
| **Bluesky** | `connectors/bluesky.py` | Public profile metadata, bio links, `getFollows` & `getFollowers` via AT Protocol (`bsky.app`) | **Zero API keys required** (works live in both backend and GitHub Pages browser mode) |
| **GitHub** | `connectors/github_conn.py` | Developer profiles enriched with `company`, `location` & `public_repos`, blogs/external links, `following` & `followers` graphs | Optional Personal Access Token (`60 req/hr` unauthenticated, `5,000 req/hr` with PAT) |
| **YouTube** | `connectors/youtube.py` | Channel titles, handles, descriptions, subscriber metrics & featured channel sections | Google Cloud **YouTube Data API v3 Key** |
| **X / Twitter** | `connectors/x_api.py` | User profiles, bio URLs, public follower metrics & `following` edges via API v2 | **X API v2 Bearer Token** (pool rotates on HTTP `429`) |
| **Instagram** | `connectors/instagram.py` | Public Business/Creator profiles & bio collaborator `@mentions`; official JSON export import | **Meta Graph API Token + IG Business User ID** (or official export JSON) |

### 2. Multi-Worker Orchestration & Credential Vault
- **Parallel BFS Frontier (`engine/runner.py`):** Spawn **1–8 concurrent worker threads** with configurable min/max request intervals (seconds), BFS depth (`1–3`), max entities cap, and persistent SQLite WAL state (`storage/db.py`).
- **Local Multi-Slot Credential Vault (`engine/credentials.py`):** Register multiple API keys per platform inside **Credential Vault** (persisted strictly locally in gitignored `data/credentials.local.json`, or bootstrapped via environment variables). Tokens rotate round-robin across workers and automatically enter cooldown on remote `429` / `x-rate-limit-reset` headers.

### 3. Calibrated Relevance Scoring, `Triage Queue` & Zero-Quota `Re-score Run`
Every discovered entity is normalized (`normalize_handle`) and scored from `0` to `100` (`engine/scoring.py`):
- **Whitelist Keywords:** `+22` points per unique match (capped at `+66`), word-boundary aware.
- **Target Domains & Personal Sites:** `+15` points when bio or external URL matches configured target domains (`github.com`, `huggingface.co`, `arxiv.org`, `hackaday.io`, etc.), or `+8` points for any verified personal website (`http://` / `https://`).
- **Follower Bounds:** `+15` points inside `[min_followers, max_followers]` (default `10 .. 5,000,000`), `-10` points outside bounds.
- **Graph Proximity Bonus:** `+20` points for explicit user/preset seeds (`depth = 0`) and `+10` points for direct neighbors of seeds (`depth = 1`).
- **Blacklist Guard:** `-60` points and immediate **hard-rejection** when `hard_reject_blacklist` is enabled.
- **Thresholds & Ambiguity Disambiguation:** Default thresholds (`approve >= 45`, `review >= 20`) plus optional **`Isolate ambiguous names/suffixes in Triage Queue`** toggle that catches unisex handles (`alex`, `jordan`, `andrea`, `chris`) or `base + suffix` variants (`alexia`, `christina`) with `< 2` confirming whitelist hits.
- **Analyst Productivity Tools:**
  - **Triage Queue Toolbar:** Search triage cards, sort by **`Score ↓` / `Score ↑` / `Followers ↓` / `Ambiguous First` / `BFS Depth ↑`**, and resolve batches in one click via **`Approve All (N)`**, **`Approve ≥ 40 (M)`**, or **`Reject All`**.
  - **Entities Inline Rescue:** One-click **`Approve`** / **`Reject`** action buttons directly in the Entities table so no misclassified account stays stuck.
  - **Zero-Quota `Re-score Run`:** Edit keywords, follower limits, ambiguity toggles, or score thresholds in **Configure Run** and click **`Re-score Run`** / **`Re-score Active Run`** to re-evaluate all cached SQLite profiles with **zero additional external API calls**.

### 4. Relationship Audit — Followers vs. Following (`engine/relationships.py`)
Integrated account-asymmetry workbench supporting both official exports and live handle audits:
- **Export Diff Mode:** Upload or paste official Instagram archives (`followers_1.json` + `following.json`, handling both `string_list_data[].value` and modern `entry.title` schemas), headered CSVs, or plain `@handle` lists.
- **Live Handle Mode:** Compare followers vs. following live on **Bluesky** and **GitHub**, or across any platform in **Demo Mode**.
- **Outputs & Tracking:** Categorizes **Not Following Back**, **Fans Only**, **Mutuals**, and **Follow-Back Ratio (%)**, supports 1-click **`+ Ignore`** whitelisting for brands/creators, and persists **Historical Follower Snapshots** in SQLite to highlight **Unfollowers Since Snapshot**.

### 5. Atomic Deduplication & Batch CSV/JSON Cleaner (`engine/deduplicator.py`)
- Enforces `UNIQUE(run_id, platform, normalized_handle)` atomically in SQLite so concurrent workers never insert duplicate entities.
- Includes a standalone **Deduplicator** tab that merges URL/case/parameter duplicates from messy historical CSV/JSON files and neutralizes spreadsheet formula injection (`=`, `+`, `-`, `@` prefixes) upon export.

---

## Project Architecture

```text
SocialGraph-Discovery-Engine/
├── app.py                        # CLI & HTTP server entrypoint
├── Dockerfile & docker-compose.yml
├── .env.example                  # Optional env vars for headless/Docker credentials
├── requirements.txt
├── assets/screenshots/           # UI showcase screenshots embedded in README
├── engine/
│   ├── models.py                 # Dataclasses: DiscoveryConfig, ProfileRecord, CredentialSlot
│   ├── presets.py                # 6 niche presets & disambiguation token defaults
│   ├── scoring.py                # URL/handle normalization, calibrated scoring & disambiguation
│   ├── relationships.py          # Followers vs. Following diff & Instagram/CSV parsers
│   ├── credentials.py            # Thread-safe local credential pool & cooldown manager
│   ├── deduplicator.py           # Batch CSV/JSON normalizer & formula-safe CSV exporter
│   └── runner.py                 # Multi-worker BFS orchestrator (Start/Pause/Resume/Stop)
├── connectors/
│   ├── base.py                   # BaseConnector contract + rate-limit/auth error handling
│   ├── bluesky.py                # Public AT Protocol XRPC connector (keyless)
│   ├── github_conn.py            # Official GitHub REST API connector (enriched bio/company/repos)
│   ├── youtube.py                # Official YouTube Data API v3 connector
│   ├── x_api.py                  # Official X API v2 connector
│   ├── instagram.py              # Official Meta Business Discovery connector
│   ├── demo_data.py & demo.py    # Deterministic multi-platform synthetic graph
├── storage/
│   └── db.py                     # Thread-safe SQLite WAL repository, bulk review & rescore
├── server/
│   └── http_app.py               # ThreadingHTTPServer REST API + static UI host
├── web/                          # Vercel Dark × OSINT Dashboard + Browser Demo fallback
├── docs/                         # Exact static mirror of web/ for GitHub Pages
└── tests/                        # Unit & HTTP integration test suite
```

---

## Quick Start

### Option A — Local Python (Zero external web-framework dependencies)

```bash
git clone https://github.com/ADCezar/SocialGraph-Discovery-Engine.git
cd SocialGraph-Discovery-Engine
pip install -r requirements.txt
python app.py --host 127.0.0.1 --port 8080
```

Open **`http://127.0.0.1:8080/`** in your browser:
- Select **Bluesky** or **GitHub** and press **`Start Discovery`** in **`Live API`** mode immediately with zero keys.
- Or click **`Demo Mode`** in the top bar (or **`Try Demo Mode`** in the banner) to simulate **X / Twitter**, **YouTube**, **Instagram**, **Bluesky**, and **GitHub** offline.

### Option B — Docker Compose

```bash
docker compose up --build
```

The container exposes port `8080` as non-root `appuser` and persists `discovery.db` + `credentials.local.json` locally in `./data` (gitignored).

---

## Setting Up Official API Keys (Live Mode)

You can register keys directly in the **Credential Vault** UI tab (`data/credentials.local.json`, gitignored) or set environment variables (see [`.env.example`](.env.example)):

1. **Bluesky (Keyless):**
   - Select **Bluesky** → **`Live API`** → press **`Start Discovery`**. No account or token needed (`public.api.bsky.app`).
2. **GitHub (Optional Personal Access Token):**
   - Works out-of-the-box without a key up to **`60 req/hr`** per IP.
   - To unlock **`5,000 req/hr`** (and add multiple rotating slots): open **GitHub Settings → Developer settings → Personal access tokens → Fine-grained tokens (or Tokens classic)**, generate a token with **read-only public access (no special scopes needed)**, and add it under **GitHub** in **Credential Vault** (or `GITHUB_TOKEN`).
3. **YouTube Data API v3 (Free Google Cloud Quota — 10,000 units/day):**
   1. Open [Google Cloud Console](https://console.cloud.google.com/) and create/select a project.
   2. Navigate to *APIs & Services → Library*, search for **YouTube Data API v3**, and click **Enable**.
   3. Open *APIs & Services → Credentials → Create Credentials → API Key* (optionally restrict the key to `YouTube Data API v3`).
   4. Paste the key into **Credential Vault → YouTube** (or `YOUTUBE_API_KEY`).
4. **Instagram:**
   - **Personal Accounts (`Relationship Audit`, zero API keys needed):** Open Instagram *Accounts Center → Your information and permissions → Download your information* (choose **JSON** format, select *Followers and following*). Upload or paste `followers_1.json` + `following.json` in **Relationship Audit → Export Diff**.
   - **Business/Creator Live Lookup (`Meta Graph API`):** Requires a Meta Developer App with a **User/Page Access Token** (`instagram_basic`, `pages_show_list`) paired with your **IG Business Account User ID** entered into **Credential Vault → Instagram** (or `INSTAGRAM_ACCESS_TOKEN` + `INSTAGRAM_IG_USER_ID`).
5. **X / Twitter API v2:**
   - Create a Project & App in the [X Developer Portal](https://developer.x.com/), generate an **App-only Bearer Token**, and add one or more tokens into **Credential Vault → X / Twitter** (or `X_BEARER_TOKEN`).
   - *Note:* Live profile lookup and `GET /2/users/:id/following` depend on your X Developer Portal tier rate limits (`Basic` / `Pro` tiers grant full `following` traversal; multiple slots rotate automatically on HTTP `429`).

---

## REST API Reference

| Method & Path | Purpose |
| :--- | :--- |
| `GET /api/health` | Runtime health & backend status (`mode: "backend"`) |
| `GET /api/meta` | Platform catalog metadata & niche presets |
| `GET /api/runs` · `POST /api/runs` | List historical runs or create & auto-start a discovery job |
| `POST /api/runs/<id>/{start,pause,resume,stop}` | Control multi-worker BFS execution |
| `GET /api/runs/<id>/profiles?status=&search=&sort=` | Filter & sort entities (`score_desc`, `score_asc`, `followers_desc`, `ambiguous_first`, `depth_asc`, `recent`) |
| `POST /api/runs/<id>/profiles/<pid>/review` | Submit single Triage/Entity approval, rejection, or dynamic keyword rule |
| `POST /api/runs/<id>/review/bulk` | Bulk approve/reject matching entities (`source_status`, optional `min_score` & `search`) |
| `POST /api/runs/<id>/rescore` | Re-score all cached entities in SQLite with updated rules & zero API quota cost |
| `GET /api/runs/<id>/graph` · `GET /api/runs/<id>/logs` | Graph topology JSON & real-time worker logs |
| `GET /api/runs/<id>/export?format=csv\|json&status=` | Formula-safe CSV / JSON download |
| `POST /api/audit/compare` · `POST /api/audit/live` | Followers vs. Following diff (exports or live handles) |
| `GET/POST/DELETE /api/audit/snapshots` | Historical follower snapshot persistence |
| `GET/POST/DELETE /api/credentials` | Manage local masked credential slots |
| `POST /api/import-dedupe` | Batch normalize, deduplicate & score CSV/JSON inputs |

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## License

Released under the [MIT License](LICENSE).
