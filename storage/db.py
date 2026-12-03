"""Thread-safe SQLite WAL repository ensuring atomic deduplication and persistent run state."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple


class DiscoveryDatabase:
    """Persistent storage for discovery runs, profiles, graph edges, BFS frontier, and logs."""

    def __init__(self, db_path: str = "data/discovery.db") -> None:
        self.db_path = db_path
        parent = os.path.dirname(db_path)
        if parent and db_path != ":memory:":
            os.makedirs(parent, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(db_path, check_same_thread=False, timeout=30.0)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.execute("PRAGMA foreign_keys=ON;")
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    platform TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    preset_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    config_json TEXT NOT NULL,
                    total_processed INTEGER NOT NULL DEFAULT 0,
                    unique_profiles INTEGER NOT NULL DEFAULT 0,
                    duplicates_skipped INTEGER NOT NULL DEFAULT 0,
                    approved_count INTEGER NOT NULL DEFAULT 0,
                    review_count INTEGER NOT NULL DEFAULT 0,
                    rejected_count INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    error_message TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    handle TEXT NOT NULL,
                    normalized_handle TEXT NOT NULL,
                    display_name TEXT NOT NULL DEFAULT '',
                    bio TEXT NOT NULL DEFAULT '',
                    followers INTEGER,
                    following_count INTEGER,
                    external_url TEXT NOT NULL DEFAULT '',
                    profile_url TEXT NOT NULL DEFAULT '',
                    depth INTEGER NOT NULL DEFAULT 0,
                    discovered_from TEXT NOT NULL DEFAULT '',
                    score INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    review_override TEXT,
                    matched_whitelist_json TEXT NOT NULL DEFAULT '[]',
                    matched_blacklist_json TEXT NOT NULL DEFAULT '[]',
                    matched_domains_json TEXT NOT NULL DEFAULT '[]',
                    ambiguity_flags_json TEXT NOT NULL DEFAULT '[]',
                    reasons_json TEXT NOT NULL DEFAULT '[]',
                    created_at REAL NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES runs(id) ON DELETE CASCADE,
                    UNIQUE(run_id, platform, normalized_handle)
                );

                CREATE TABLE IF NOT EXISTS edges (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    source_handle TEXT NOT NULL,
                    target_handle TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES runs(id) ON DELETE CASCADE,
                    UNIQUE(run_id, source_handle, target_handle)
                );

                CREATE TABLE IF NOT EXISTS frontier (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    handle TEXT NOT NULL,
                    normalized_handle TEXT NOT NULL,
                    depth INTEGER NOT NULL DEFAULT 0,
                    discovered_from TEXT NOT NULL DEFAULT '',
                    state TEXT NOT NULL DEFAULT 'pending',
                    FOREIGN KEY (run_id) REFERENCES runs(id) ON DELETE CASCADE,
                    UNIQUE(run_id, normalized_handle)
                );

                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    ts REAL NOT NULL,
                    level TEXT NOT NULL,
                    worker_id TEXT NOT NULL DEFAULT 'system',
                    message TEXT NOT NULL,
                    FOREIGN KEY (run_id) REFERENCES runs(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS audit_snapshots (
                    id TEXT PRIMARY KEY,
                    platform TEXT NOT NULL,
                    account_label TEXT NOT NULL,
                    followers_json TEXT NOT NULL,
                    following_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS custom_presets (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    preset_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_edges_run_target ON edges(run_id, target_handle);
                CREATE INDEX IF NOT EXISTS idx_profiles_run_score ON profiles(run_id, score DESC);
                CREATE INDEX IF NOT EXISTS idx_frontier_claim ON frontier(run_id, state, depth, id);
                CREATE INDEX IF NOT EXISTS idx_logs_run_id ON logs(run_id, id DESC);
                """
            )
            self._conn.commit()

    def recover_interrupted_runs(self) -> int:
        """Reset stale in_progress frontier items and pause any runs left running on startup."""
        with self._lock:
            stale_runs = self._conn.execute(
                "SELECT id FROM runs WHERE status = 'running'"
            ).fetchall()
            self._conn.execute(
                "UPDATE frontier SET state = 'pending' WHERE state = 'in_progress'"
            )
            if not stale_runs:
                self._conn.commit()
                return 0
            now = time.time()
            for r in stale_runs:
                rid = r["id"]
                self._conn.execute(
                    "UPDATE runs SET status = 'paused', updated_at = ? WHERE id = ?",
                    (now, rid),
                )
                self._conn.execute(
                    "INSERT INTO logs (run_id, ts, level, worker_id, message) VALUES (?, ?, 'WARN', 'system', ?)",
                    (rid, now, "Recovered interrupted run on server startup; paused cleanly."),
                )
            self._conn.commit()
            return len(stale_runs)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def create_run(self, config_dict: Dict[str, Any]) -> Dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        now = time.time()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO runs (id, platform, mode, preset_id, status, config_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'idle', ?, ?, ?)
                """,
                (
                    run_id,
                    config_dict.get("platform", "x"),
                    config_dict.get("mode", "demo"),
                    config_dict.get("preset_id", "ai-ml"),
                    json.dumps(config_dict),
                    now,
                    now,
                ),
            )
            self._conn.commit()
        return self.get_run(run_id)  # type: ignore[return-value]

    def _row_to_run(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["config"] = json.loads(d.pop("config_json", "{}"))
        return d

    def get_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
            return self._row_to_run(row) if row else None

    def list_runs(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [self._row_to_run(r) for r in rows]

    def update_run_status(self, run_id: str, status: str, error_message: str = "") -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE runs SET status = ?, error_message = ?, updated_at = ? WHERE id = ?",
                (status, error_message, time.time(), run_id),
            )
            self._conn.commit()

    def delete_run(self, run_id: str) -> bool:
        """Delete a single run and all cascaded profiles, edges, frontier items, and logs."""
        with self._lock:
            cur = self._conn.execute("DELETE FROM runs WHERE id = ?", (run_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def delete_all_runs(self) -> int:
        """Delete all discovery runs and cascaded artifacts cleanly."""
        with self._lock:
            cur = self._conn.execute("DELETE FROM runs")
            self._conn.commit()
            return int(cur.rowcount)

    def enqueue_frontier(
        self, run_id: str, handle: str, normalized_handle: str, depth: int, discovered_from: str = ""
    ) -> bool:
        """Insert a handle into the BFS frontier if not already seen in this run."""
        if not normalized_handle:
            return False
        with self._lock:
            cur = self._conn.execute(
                """
                INSERT OR IGNORE INTO frontier (run_id, handle, normalized_handle, depth, discovered_from, state)
                VALUES (?, ?, ?, ?, ?, 'pending')
                """,
                (run_id, handle, normalized_handle, depth, discovered_from),
            )
            self._conn.commit()
            return cur.rowcount > 0

    def claim_next_frontier(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Atomically claim the next pending frontier item for a worker."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT id, handle, normalized_handle, depth, discovered_from
                FROM frontier
                WHERE run_id = ? AND state = 'pending'
                ORDER BY depth ASC, id ASC
                LIMIT 1
                """,
                (run_id,),
            ).fetchone()
            if not row:
                return None
            self._conn.execute(
                "UPDATE frontier SET state = 'in_progress' WHERE id = ?", (row["id"],)
            )
            self._conn.commit()
            return dict(row)

    def complete_frontier(self, item_id: int, state: str = "done") -> None:
        with self._lock:
            self._conn.execute("UPDATE frontier SET state = ? WHERE id = ?", (state, item_id))
            self._conn.commit()

    def reset_in_progress_frontier(self, run_id: str) -> None:
        """Requeue any interrupted in_progress frontier rows when resuming or stopping."""
        with self._lock:
            self._conn.execute(
                "UPDATE frontier SET state = 'pending' WHERE run_id = ? AND state = 'in_progress'",
                (run_id,),
            )
            self._conn.commit()

    def count_pending_or_active(self, run_id: str) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COUNT(*) AS cnt FROM frontier WHERE run_id = ? AND state IN ('pending', 'in_progress')",
                (run_id,),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def upsert_profile_if_new(self, run_id: str, p: Dict[str, Any]) -> Tuple[bool, Optional[int]]:
        """Atomically insert scored profile; increment duplicates_skipped if already present."""
        with self._lock:
            self._conn.execute(
                "UPDATE runs SET total_processed = total_processed + 1, updated_at = ? WHERE id = ?",
                (time.time(), run_id),
            )
            cur = self._conn.execute(
                """
                INSERT OR IGNORE INTO profiles (
                    run_id, platform, handle, normalized_handle, display_name, bio,
                    followers, following_count, external_url, profile_url,
                    depth, discovered_from, score, status,
                    matched_whitelist_json, matched_blacklist_json,
                    matched_domains_json, ambiguity_flags_json, reasons_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    p["platform"],
                    p["handle"],
                    p["normalized_handle"],
                    p.get("display_name", ""),
                    p.get("bio", ""),
                    p.get("followers"),
                    p.get("following_count"),
                    p.get("external_url", ""),
                    p.get("profile_url", ""),
                    int(p.get("depth", 0)),
                    p.get("discovered_from", ""),
                    int(p.get("score", 0)),
                    p.get("status", "review"),
                    json.dumps(p.get("matched_whitelist", [])),
                    json.dumps(p.get("matched_blacklist", [])),
                    json.dumps(p.get("matched_domains", [])),
                    json.dumps(p.get("ambiguity_flags", [])),
                    json.dumps(p.get("reasons", [])),
                    time.time(),
                ),
            )
            if cur.rowcount == 0:
                self._conn.execute(
                    "UPDATE runs SET duplicates_skipped = duplicates_skipped + 1 WHERE id = ?",
                    (run_id,),
                )
                self._conn.commit()
                return False, None

            profile_id = cur.lastrowid
            self.recompute_run_counts(run_id)
            return True, profile_id

    def increment_duplicate_skipped(self, run_id: str, count: int = 1) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE runs SET duplicates_skipped = duplicates_skipped + ?, updated_at = ? WHERE id = ?",
                (count, time.time(), run_id),
            )
            self._conn.commit()

    def add_edge(self, run_id: str, source_handle: str, target_handle: str) -> None:
        if not source_handle or not target_handle or source_handle == target_handle:
            return
        with self._lock:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO edges (run_id, source_handle, target_handle)
                VALUES (?, ?, ?)
                """,
                (run_id, source_handle.lower(), target_handle.lower()),
            )
            self._conn.commit()

    def recompute_run_counts(self, run_id: str) -> None:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT COALESCE(review_override, status) AS eff_status, COUNT(*) AS cnt
                FROM profiles WHERE run_id = ?
                GROUP BY eff_status
                """,
                (run_id,),
            ).fetchall()
            counts = {"approved": 0, "review": 0, "rejected": 0}
            for r in rows:
                counts[r["eff_status"]] = int(r["cnt"])
            unique_total = sum(counts.values())
            self._conn.execute(
                """
                UPDATE runs
                SET unique_profiles = ?, approved_count = ?, review_count = ?, rejected_count = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    unique_total,
                    counts["approved"],
                    counts["review"],
                    counts["rejected"],
                    time.time(),
                    run_id,
                ),
            )
            self._conn.commit()

    def set_profile_review(self, run_id: str, profile_id: int, decision: str) -> Optional[Dict[str, Any]]:
        if decision not in ("approved", "rejected"):
            raise ValueError("Decision must be 'approved' or 'rejected'.")
        with self._lock:
            cur = self._conn.execute(
                "UPDATE profiles SET review_override = ? WHERE id = ? AND run_id = ?",
                (decision, profile_id, run_id),
            )
            if cur.rowcount == 0:
                return None
            self.recompute_run_counts(run_id)
            row = self._conn.execute(
                "SELECT * FROM profiles WHERE id = ?", (profile_id,)
            ).fetchone()
            return self._row_to_profile(row) if row else None

    def bulk_review_profiles(
        self,
        run_id: str,
        decision: str,
        source_status: str = "review",
        min_score: Optional[int] = None,
        search: str = "",
    ) -> Dict[str, Any]:
        """Bulk approve or reject profiles matching status, minimum score, and search filter."""
        if decision not in ("approved", "rejected"):
            raise ValueError("Decision must be 'approved' or 'rejected'.")
        if source_status not in ("review", "rejected", "approved", "all"):
            raise ValueError("Invalid source_status filter.")
        with self._lock:
            run = self.get_run(run_id)
            if not run:
                raise ValueError(f"Run '{run_id}' not found.")
            where = ["run_id = ?"]
            params: List[Any] = [decision, run_id]
            if source_status != "all":
                where.append("COALESCE(review_override, status) = ?")
                params.append(source_status)
            if min_score is not None:
                where.append("score >= ?")
                params.append(int(min_score))
            if search.strip():
                like = f"%{search.strip().lower()}%"
                where.append("(LOWER(handle) LIKE ? OR LOWER(display_name) LIKE ? OR LOWER(bio) LIKE ?)")
                params.extend([like, like, like])

            cur = self._conn.execute(
                f"UPDATE profiles SET review_override = ? WHERE {' AND '.join(where)}",
                params,
            )
            self.recompute_run_counts(run_id)
            updated_count = int(cur.rowcount)
            self.add_log(
                run_id,
                "INFO",
                "review",
                f"Bulk action: set {updated_count} profile(s) to '{decision}'.",
            )
            return {"updated_count": updated_count, "run": self.get_run(run_id)}

    def rescore_run_profiles(
        self,
        run_id: str,
        config: Any,
        clear_overrides: bool = False,
    ) -> Dict[str, Any]:
        """Re-score already fetched profiles in SQLite against updated criteria without API calls."""
        from engine.models import DiscoveryConfig
        from engine.scoring import score_profile

        cfg = config.normalized() if isinstance(config, DiscoveryConfig) else DiscoveryConfig.from_dict(config)
        with self._lock:
            run = self.get_run(run_id)
            if not run:
                raise ValueError(f"Run '{run_id}' not found.")
            rows = self._conn.execute(
                "SELECT * FROM profiles WHERE run_id = ?", (run_id,)
            ).fetchall()
            rescored_count = 0
            for r in rows:
                prof_input = {
                    "platform": r["platform"],
                    "handle": r["handle"],
                    "normalized_handle": r["normalized_handle"],
                    "display_name": r["display_name"],
                    "bio": r["bio"],
                    "followers": r["followers"],
                    "following_count": r["following_count"],
                    "external_url": r["external_url"],
                    "profile_url": r["profile_url"],
                    "depth": r["depth"],
                }
                res = score_profile(prof_input, cfg)
                if clear_overrides:
                    self._conn.execute(
                        """
                        UPDATE profiles
                        SET score = ?, status = ?, review_override = NULL,
                            matched_whitelist_json = ?, matched_blacklist_json = ?,
                            matched_domains_json = ?, ambiguity_flags_json = ?, reasons_json = ?
                        WHERE id = ?
                        """,
                        (
                            int(res["score"]),
                            res["status"],
                            json.dumps(res["matched_whitelist"]),
                            json.dumps(res["matched_blacklist"]),
                            json.dumps(res["matched_domains"]),
                            json.dumps(res["ambiguity_flags"]),
                            json.dumps(res["reasons"]),
                            r["id"],
                        ),
                    )
                else:
                    self._conn.execute(
                        """
                        UPDATE profiles
                        SET score = ?, status = ?,
                            matched_whitelist_json = ?, matched_blacklist_json = ?,
                            matched_domains_json = ?, ambiguity_flags_json = ?, reasons_json = ?
                        WHERE id = ?
                        """,
                        (
                            int(res["score"]),
                            res["status"],
                            json.dumps(res["matched_whitelist"]),
                            json.dumps(res["matched_blacklist"]),
                            json.dumps(res["matched_domains"]),
                            json.dumps(res["ambiguity_flags"]),
                            json.dumps(res["reasons"]),
                            r["id"],
                        ),
                    )
                rescored_count += 1

            self._conn.execute(
                "UPDATE runs SET config_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(cfg.to_dict()), time.time(), run_id),
            )
            self.recompute_run_counts(run_id)
            updated_run = self.get_run(run_id)
            self.add_log(
                run_id,
                "INFO",
                "scoring",
                (
                    f"Re-scored {rescored_count} cached profile(s): "
                    f"{updated_run['approved_count']} approved, "
                    f"{updated_run['review_count']} review, "
                    f"{updated_run['rejected_count']} rejected."
                ),
            )
            return {"rescored_count": rescored_count, "run": updated_run}

    def append_run_keyword(self, run_id: str, list_field: str, keyword: str) -> None:
        """Persist a new whitelist or blacklist token into the run's stored config."""
        clean = str(keyword or "").strip().lower()
        if not clean or list_field not in ("whitelist_keywords", "blacklist_keywords"):
            return
        with self._lock:
            row = self._conn.execute(
                "SELECT config_json FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
            if not row:
                return
            cfg = json.loads(row["config_json"])
            lst = cfg.get(list_field) or []
            if clean not in lst:
                lst.append(clean)
                cfg[list_field] = lst
                self._conn.execute(
                    "UPDATE runs SET config_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(cfg), time.time(), run_id),
                )
                self._conn.commit()

    def _row_to_profile(self, row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["matched_whitelist"] = json.loads(d.pop("matched_whitelist_json", "[]"))
        d["matched_blacklist"] = json.loads(d.pop("matched_blacklist_json", "[]"))
        d["matched_domains"] = json.loads(d.pop("matched_domains_json", "[]"))
        d["ambiguity_flags"] = json.loads(d.pop("ambiguity_flags_json", "[]"))
        d["reasons"] = json.loads(d.pop("reasons_json", "[]"))
        d["effective_status"] = d["review_override"] or d["status"]
        return d

    def list_profiles(
        self,
        run_id: str,
        status: str = "",
        search: str = "",
        sort: str = "score_desc",
    ) -> List[Dict[str, Any]]:
        with self._lock:
            query = """
                SELECT p.*, COALESCE(deg.in_degree, 0) AS in_degree
                FROM profiles p
                LEFT JOIN (
                    SELECT target_handle, COUNT(DISTINCT source_handle) AS in_degree
                    FROM edges
                    WHERE run_id = ?
                    GROUP BY target_handle
                ) deg ON deg.target_handle = p.normalized_handle
                WHERE p.run_id = ?
            """
            params: List[Any] = [run_id, run_id]
            if status in ("approved", "review", "rejected"):
                query += " AND COALESCE(p.review_override, p.status) = ?"
                params.append(status)
            if search.strip():
                like = f"%{search.strip().lower()}%"
                query += " AND (LOWER(p.handle) LIKE ? OR LOWER(p.display_name) LIKE ? OR LOWER(p.bio) LIKE ?)"
                params.extend([like, like, like])

            order_clause = {
                "score_desc": "p.score DESC, COALESCE(p.followers, 0) DESC",
                "score_asc": "p.score ASC, COALESCE(p.followers, 0) ASC",
                "followers_desc": "COALESCE(p.followers, 0) DESC, p.score DESC",
                "hub_desc": "COALESCE(deg.in_degree, 0) DESC, p.score DESC, COALESCE(p.followers, 0) DESC",
                "ambiguous_first": "(CASE WHEN p.ambiguity_flags_json != '[]' THEN 0 ELSE 1 END) ASC, p.score DESC, COALESCE(p.followers, 0) DESC",
                "depth_asc": "p.depth ASC, p.score DESC",
                "recent": "p.id DESC",
            }.get(sort, "p.score DESC, COALESCE(p.followers, 0) DESC")

            rows = self._conn.execute(f"{query} ORDER BY {order_clause}", params).fetchall()
            out: List[Dict[str, Any]] = []
            for r in rows:
                d = self._row_to_profile(r)
                d["in_degree"] = int(d.get("in_degree") or 0)
                out.append(d)
            return out

    def list_master_profiles(self, status: str = "approved", platform: str = "") -> Dict[str, Any]:
        """Aggregate and deduplicate entities across all saved runs into a master dataset."""
        with self._lock:
            runs_cnt_row = self._conn.execute("SELECT COUNT(*) AS cnt FROM runs").fetchone()
            runs_scanned = int(runs_cnt_row["cnt"]) if runs_cnt_row else 0
            query = """
                SELECT p.*, COALESCE(deg.in_degree, 0) AS in_degree
                FROM profiles p
                LEFT JOIN (
                    SELECT run_id, target_handle, COUNT(DISTINCT source_handle) AS in_degree
                    FROM edges
                    GROUP BY run_id, target_handle
                ) deg ON deg.run_id = p.run_id AND deg.target_handle = p.normalized_handle
                WHERE 1=1
            """
            params: List[Any] = []
            if status in ("approved", "review", "rejected"):
                query += " AND COALESCE(p.review_override, p.status) = ?"
                params.append(status)
            if platform.strip():
                query += " AND LOWER(p.platform) = ?"
                params.append(platform.strip().lower())
            query += " ORDER BY p.score DESC, COALESCE(p.followers, 0) DESC, p.id DESC"

            rows = self._conn.execute(query, params).fetchall()
            deduped: Dict[Tuple[str, str], Dict[str, Any]] = {}
            seen_runs: Dict[Tuple[str, str], set] = {}
            for r in rows:
                p = self._row_to_profile(r)
                in_deg = int(p.get("in_degree") or 0)
                key = (p["platform"], p["normalized_handle"])
                if key not in deduped:
                    p["in_degree"] = in_deg
                    p["max_in_degree"] = in_deg
                    deduped[key] = p
                    seen_runs[key] = {p["run_id"]}
                else:
                    seen_runs[key].add(p["run_id"])
                    if in_deg > deduped[key].get("max_in_degree", 0):
                        deduped[key]["max_in_degree"] = in_deg
                        deduped[key]["in_degree"] = in_deg

            master_list: List[Dict[str, Any]] = []
            for key, item in deduped.items():
                item["seen_in_runs"] = len(seen_runs[key])
                master_list.append(item)

            return {
                "runs_scanned": runs_scanned,
                "total_rows": len(rows),
                "unique_count": len(master_list),
                "duplicates_merged": max(0, len(rows) - len(master_list)),
                "profiles": master_list,
            }

    def list_custom_presets(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, name, preset_json, created_at FROM custom_presets ORDER BY created_at DESC"
            ).fetchall()
            result: List[Dict[str, Any]] = []
            for r in rows:
                data = json.loads(r["preset_json"])
                data["id"] = r["id"]
                data["name"] = r["name"]
                data["is_custom"] = True
                result.append(data)
            return result

    def save_custom_preset(self, preset_dict: Dict[str, Any]) -> Dict[str, Any]:
        name = str(preset_dict.get("name") or "").strip()[:80]
        if not name:
            raise ValueError("Preset name is required.")
        raw_id = str(preset_dict.get("id") or "").strip()
        if raw_id and raw_id.startswith("custom_"):
            preset_id = "".join(ch for ch in raw_id if ch.isalnum() or ch in ("-", "_"))[:40]
        else:
            slug = "".join(ch if ch.isalnum() else "-" for ch in name.lower()).strip("-")[:20] or "preset"
            preset_id = f"custom_{slug}_{uuid.uuid4().hex[:6]}"
        payload = {
            "id": preset_id,
            "name": name,
            "description": str(preset_dict.get("description") or "User custom discovery preset").strip(),
            "search_query": str(preset_dict.get("search_query") or "").strip(),
            "seeds": preset_dict.get("seeds") if isinstance(preset_dict.get("seeds"), dict) else {},
            "whitelist_keywords": list(preset_dict.get("whitelist_keywords") or []),
            "blacklist_keywords": list(preset_dict.get("blacklist_keywords") or []),
            "target_domains": list(preset_dict.get("target_domains") or []),
            "ambiguous_tokens": list(preset_dict.get("ambiguous_tokens") or []),
            "disambiguation_suffixes": list(preset_dict.get("disambiguation_suffixes") or []),
            "is_custom": True,
        }
        now = time.time()
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO custom_presets (id, name, preset_json, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (preset_id, name, json.dumps(payload), now),
            )
            self._conn.commit()
        return payload

    def delete_custom_preset(self, preset_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM custom_presets WHERE id = ?", (preset_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def get_graph(self, run_id: str) -> Dict[str, Any]:
        with self._lock:
            profiles = self.list_profiles(run_id, sort="depth_asc")
            edges = self._conn.execute(
                "SELECT source_handle, target_handle FROM edges WHERE run_id = ?", (run_id,)
            ).fetchall()
            nodes = [
                {
                    "id": p["normalized_handle"],
                    "handle": p["handle"],
                    "display_name": p["display_name"] or p["handle"],
                    "status": p["effective_status"],
                    "score": p["score"],
                    "followers": p["followers"],
                    "depth": p["depth"],
                    "in_degree": int(p.get("in_degree") or 0),
                    "platform": p["platform"],
                    "profile_url": p["profile_url"],
                }
                for p in profiles
            ]
            return {
                "nodes": nodes,
                "edges": [{"source": e["source_handle"], "target": e["target_handle"]} for e in edges],
            }

    def add_log(self, run_id: str, level: str, worker_id: str, message: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO logs (run_id, ts, level, worker_id, message) VALUES (?, ?, ?, ?, ?)",
                (run_id, time.time(), level.upper(), worker_id, message),
            )
            self._conn.commit()

    def get_logs(self, run_id: str, limit: int = 120) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, ts, level, worker_id, message FROM logs WHERE run_id = ? ORDER BY id DESC LIMIT ?",
                (run_id, limit),
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    # Relationship Audit Snapshots
    def save_audit_snapshot(
        self,
        platform: str,
        account_label: str,
        followers: List[Dict[str, Any]],
        following: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        snap_id = uuid.uuid4().hex[:10]
        now = time.time()
        clean_label = str(account_label or "manual-export").strip()[:80]
        clean_plat = str(platform or "instagram").strip().lower()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO audit_snapshots (id, platform, account_label, followers_json, following_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (snap_id, clean_plat, clean_label, json.dumps(followers), json.dumps(following), now),
            )
            self._conn.commit()
        return {
            "id": snap_id,
            "platform": clean_plat,
            "account_label": clean_label,
            "followers_count": len(followers),
            "following_count": len(following),
            "created_at": now,
        }

    def list_audit_snapshots(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, platform, account_label, followers_json, following_json, created_at FROM audit_snapshots ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            result = []
            for r in rows:
                followers = json.loads(r["followers_json"])
                following = json.loads(r["following_json"])
                result.append(
                    {
                        "id": r["id"],
                        "platform": r["platform"],
                        "account_label": r["account_label"],
                        "followers_count": len(followers),
                        "following_count": len(following),
                        "created_at": r["created_at"],
                    }
                )
            return result

    def get_audit_snapshot(self, snapshot_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM audit_snapshots WHERE id = ?", (snapshot_id,)
            ).fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "platform": row["platform"],
                "account_label": row["account_label"],
                "followers": json.loads(row["followers_json"]),
                "following": json.loads(row["following_json"]),
                "created_at": row["created_at"],
            }

    def delete_audit_snapshot(self, snapshot_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM audit_snapshots WHERE id = ?", (snapshot_id,))
            self._conn.commit()
            return cur.rowcount > 0
