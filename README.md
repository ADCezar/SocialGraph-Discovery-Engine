# SocialGraph — OSINT Discovery & Relationship Workbench

A modular, multi-platform **Social Graph Discovery, Relationship Audit, Scoring & Deduplication Workbench** styled in a **Vercel Minimalist Dark × OSINT** aesthetic and built with **Python 3, SQLite (WAL), vanilla HTML5/CSS3/JS, and Docker**, including a full client-side Live Demo deployable directly on GitHub Pages.

🌐 **Live Demo:** [https://adcezar.github.io/SocialGraph-Discovery-Engine/](https://adcezar.github.io/SocialGraph-Discovery-Engine/)

> **Design & Compliance Philosophy:** Built strictly around **official REST/Graph APIs** and user-provided **official data exports** (no cookie hijacking, headless browser automation, or anti-bot evasion). Every sensitive API token stays strictly local and is masked across both UI and HTTP responses.

---

## Key Capabilities

### 1. Multi-Platform Graph Discovery (`Live API` & `Demo Mode`)
Switch between **5 supported platforms** directly from the top command bar and run either against live remote endpoints (**`Live API`**, active by default) or an offline multi-niche dataset (**`Demo Mode`**) for zero-key demonstrations:

| Platform | Connector | Data Retrieved | Live Authentication |
| :--- | :--- | :--- | :--- |
| **Bluesky** | `connectors/bluesky.py` | Public profile metadata, bio links, `getFollows` & `getFollowers` via AT Protocol (`bsky.app`) | **Zero API keys required** (works live in both backend and GitHub Pages browser mode) |
| **GitHub** | `connectors/github_conn.py` | Developer profiles, blogs/external links, `following` & `followers` graphs | Optional Personal Access Token (`60 req/hr` free, `5,000 req/hr` with PAT) |
| **YouTube** | `connectors/youtube.py` | Channel titles, handles, descriptions, subscriber metrics & featured channel sections | Google Cloud **YouTube Data API v3 Key** |
| **X / Twitter** | `connectors/x_api.py` | User profiles, bio URLs, public follower metrics & `following` edges via API v2 | **X API v2 Bearer Token** (pool rotates on HTTP `429`) |
| **Instagram** | `connectors/instagram.py` | Public Business/Creator profiles & bio collaborator `@mentions`; official JSON export import | **Meta Graph API Token + IG Business User ID** (or official export JSON) |

### 2. Multi-Worker Orchestration & Credential Vault
- **Parallel BFS Frontier (`engine/runner.py`):** Spawn **1–8 concurrent worker threads** with configurable min/max request intervals (seconds), BFS depth (`1–3`), max entities cap, and instant **Start / Pause / Resume / Stop / Reset** controls backed by persistent SQLite WAL state (`storage/db.py`).
- **Local Multi-Slot Credential Vault (`engine/credentials.py`):** Register multiple API keys per platform inside the **Credential Vault** (persisted only in gitignored `data/credentials.local.json`, or bootstrapped via environment variables). Tokens are selected round-robin across workers and automatically placed on cooldown when remote `429` / `x-rate-limit-reset` headers are received.

### 3. Weighted Relevance Scoring & `Triage Queue` Disambiguation (`engine/scoring.py`)
Every discovered entity is normalized (`normalize_handle`) and scored from `0` to `100`:
- **Whitelist Keywords:** `+18` points per unique match (capped at `+60`), word-boundary aware.
- **Target Domains:** `+20` points when bio or website matches configured domains (`github.com`, `huggingface.co`, `arxiv.org`, `hackaday.io`, etc.).
- **Follower Bounds:** `+15` points inside `[min_followers, max_followers]`, `-20` points outside bounds.
- **Blacklist Guard:** `-60` points and immediate **hard-rejection** when `hard_reject_blacklist` is enabled.
- **Ambiguous Name & Suffix Disambiguation:** Detects unisex names or generic tokens (`alex`, `jordan`, `andrea`, `chris`, `studio`, etc.) and **`base + suffix` variants** (`alexia`, `alexdev`, `christina`). Profiles with ambiguity flags and `< 2` confirming whitelist hits are isolated into the **`Triage Queue`** (`Needs Review`) for 1-click **Approve / Reject / + Whitelist / + Blacklist** rather than silently polluting exports.

### 4. Relationship Audit — Followers vs. Following (`engine/relationships.py`)
Integrated account-asymmetry workbench supporting both official exports and live handle audits:
- **Export Diff Mode:** Upload or paste official Instagram archives (`followers_1.json` + `following.json`, handling both `string_list_data[].value` and modern `entry.title` schemas), headered CSVs, or plain `@handle` lists.
- **Live Handle Mode:** Compare followers vs. following live on **Bluesky** and **GitHub**, or across any platform in **Demo Mode**.
- **Outputs & Tracking:** Categorizes **Not Following Back**, **Fans Only**, **Mutuals**, and **Follow-Back Ratio (%)**, supports 1-click **`+ Ignore`** whitelisting for brands/creators, and persists **Historical Follower Snapshots** in SQLite to highlight **Unfollowers Since Snapshot**.

### 5. Atomic Deduplication & Batch CSV/JSON Cleaner (`engine/deduplicator.py`)
- Enforces `UNIQUE(run_id, platform, normalized_handle)` atomically at the database level so concurrent workers never insert duplicate entities.
- Includes a standalone **Deduplicator** tab that merges URL/case/parameter duplicates from messy historical CSV/JSON files and neutralizes spreadsheet formula injection (`=`, `+`, `-`, `@` prefixes) upon export.

---

## Project Architecture

```text
SocialGraph-Discovery-Engine/
├── app.py                        # CLI & HTTP server entrypoint
├── Dockerfile & docker-compose.yml
├── .env.example                  # Optional env vars for headless/Docker credentials
├── requirements.txt
├── engine/
│   ├── models.py                 # Dataclasses: DiscoveryConfig, ProfileRecord, CredentialSlot
│   ├── presets.py                # 6 niche presets & disambiguation token defaults
│   ├── scoring.py                # URL/handle normalization, scoring & suffix disambiguation
│   ├── relationships.py          # Followers vs. Following diff & Instagram/CSV parsers
│   ├── credentials.py            # Thread-safe local credential pool & cooldown manager
│   ├── deduplicator.py           # Batch CSV/JSON normalizer & formula-safe CSV exporter
│   └── runner.py                 # Multi-worker BFS orchestrator (Start/Pause/Resume/Stop)
├── connectors/
│   ├── base.py                   # BaseConnector contract + rate-limit/auth error handling
│   ├── bluesky.py                # Public AT Protocol XRPC connector (keyless)
│   ├── github_conn.py            # Official GitHub REST API connector
│   ├── youtube.py                # Official YouTube Data API v3 connector
│   ├── x_api.py                  # Official X API v2 connector
│   ├── instagram.py              # Official Meta Business Discovery connector
│   ├── demo_data.py & demo.py    # Deterministic multi-platform synthetic graph
├── storage/
│   └── db.py                     # Thread-safe SQLite WAL repository + audit_snapshots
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

Open **`http://127.0.0.1:8080/`** in your browser.
- Select **Bluesky** or **GitHub** and press **Start** in **Live API** mode immediately with zero keys.
- Or click **`Try Demo Mode`** in the top banner to test **X / Twitter**, **YouTube**, **Instagram**, **Bluesky**, and **GitHub** offline.

### Option B — Docker Compose

```bash
docker compose up --build
```

The container exposes port `8080` as non-root `appuser` and persists `discovery.db` + `credentials.local.json` locally in `./data` (gitignored).

---

## Setting Up Official API Keys (Live Mode)

Add tokens locally in the **Credential Vault** tab (or via environment variables shown in [`.env.example`](.env.example)):

1. **Bluesky (Keyless):** Select `Bluesky` → `Live API` → press **Start**. No account or token needed.
2. **GitHub (Optional PAT):** Works unauthenticated up to `60 req/hr`. For `5,000 req/hr`, create a fine-grained/classic **Personal Access Token (no scopes needed for public profiles)** at GitHub Settings → Developer Settings and add it under `GitHub` in the Vault.
3. **YouTube Data API v3 (Free Google Cloud Quota — 10,000 units/day):**
   1. Open [Google Cloud Console](https://console.cloud.google.com/) and create/select a project.
   2. Enable **YouTube Data API v3** under *APIs & Services → Library*.
   3. Go to *Credentials → Create Credentials → API Key*.
   4. Paste the key into **Credential Vault → YouTube** and switch to **Live API**.
4. **Instagram:**
   - **Recommended for Personal Accounts (`Relationship Audit`):** Request *Download Your Information* (JSON format) in Instagram Accounts Center and load `followers_1.json` + `following.json` inside **Relationship Audit → Export Diff**.
   - **Business/Creator Live Lookup:** Requires a Meta Developer App **Access Token** (`instagram_basic` / `pages_show_list`) alongside your **IG Business Account User ID** entered into Credential Vault.
5. **X / Twitter API v2:**
   - Create an App in the [X Developer Portal](https://developer.x.com/) and copy the **Bearer Token** into **Credential Vault → X / Twitter**.
   - *Note:* Profile & `/following` lookup endpoints are subject to your X Developer Portal tier rate limits and endpoint entitlements (`Basic`/`Pro` tiers grant full `GET /2/users/:id/following` access).

---

## REST API Reference

| Method & Path | Purpose |
| :--- | :--- |
| `GET /api/health` | Runtime health & backend status (`mode: "backend"`) |
| `GET /api/meta` | Platform catalog metadata & niche presets |
| `GET /api/runs` · `POST /api/runs` | List runs or create & auto-start a discovery job |
| `POST /api/runs/<id>/{start,pause,resume,stop}` | Control multi-worker BFS execution |
| `GET /api/runs/<id>/profiles` · `POST /api/runs/<id>/profiles/<pid>/review` | Filter entities & submit Triage Queue decisions |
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
