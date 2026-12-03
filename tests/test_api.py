"""HTTP REST API integration tests against live ThreadingHTTPServer on ephemeral port."""

import json
import os
import tempfile
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from engine.presets import get_preset
from server.http_app import create_http_server


class TestHttpApi(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "api.db")
        self.cred_path = os.path.join(self.tmpdir.name, "api_creds.json")
        self.httpd, self.ctx = create_http_server(
            host="127.0.0.1",
            port=0,
            db_path=self.db_path,
            credentials_path=self.cred_path,
        )
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.ctx.orchestrator.stop_all()
        self.httpd.shutdown()
        self.httpd.server_close()
        self.ctx.db.close()
        self.tmpdir.cleanup()

    def _req(self, path: str, method: str = "GET", body: dict = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = Request(f"{self.base}{path}", data=data, headers=headers, method=method)
        with urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, resp.headers.get("Content-Type", ""), raw

    def test_health_meta_credentials_and_path_traversal(self) -> None:
        status, _, raw = self._req("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["status"], "ok")

        status, _, raw = self._req("/api/meta")
        meta = json.loads(raw)
        self.assertEqual(len(meta["platforms"]), 5)
        self.assertGreaterEqual(len(meta["presets"]), 6)

        # Credentials masking check
        status, _, raw = self._req(
            "/api/credentials",
            method="POST",
            body={"platform": "youtube", "label": "YT-Test", "token": "AIzaSecret9988"},
        )
        self.assertEqual(status, 201)
        created = json.loads(raw)["credential"]
        self.assertEqual(created["token_masked"], "****9988")
        self.assertNotIn("AIzaSecret", raw)

        status, _, _ = self._req(f"/api/credentials/{created['id']}", method="DELETE")
        self.assertEqual(status, 200)

        # Path traversal guard check
        with self.assertRaises(HTTPError) as ctx_err:
            urlopen(f"{self.base}/../../app.py", timeout=3)
        self.assertIn(ctx_err.exception.code, (403, 404))
        ctx_err.exception.close()

    def test_full_run_review_graph_export_and_dedupe_endpoints(self) -> None:
        preset = get_preset("ai-ml")
        status, _, raw = self._req(
            "/api/runs",
            method="POST",
            body={
                "auto_start": True,
                "config": {
                    "platform": "youtube",
                    "mode": "demo",
                    "preset_id": "ai-ml",
                    "seed_handles": ["KarpathyLab", "MlSystemsRo"],
                    "whitelist_keywords": preset["whitelist_keywords"],
                    "blacklist_keywords": preset["blacklist_keywords"],
                    "target_domains": preset["target_domains"],
                    "workers": 3,
                    "interval_min": 0.05,
                    "interval_max": 0.08,
                    "max_depth": 2,
                    "max_profiles": 18,
                },
            },
        )
        self.assertEqual(status, 201)
        run_id = json.loads(raw)["run"]["id"]

        deadline = time.time() + 10.0
        while time.time() < deadline:
            _, _, r_raw = self._req(f"/api/runs/{run_id}")
            if json.loads(r_raw)["run"]["status"] == "completed":
                break
            time.sleep(0.1)

        _, _, prof_raw = self._req(f"/api/runs/{run_id}/profiles")
        profiles = json.loads(prof_raw)["profiles"]
        self.assertGreater(len(profiles), 4)

        review_items = [p for p in profiles if p["effective_status"] == "review"]
        if review_items:
            pid = review_items[0]["id"]
            st, _, rev_raw = self._req(
                f"/api/runs/{run_id}/profiles/{pid}/review",
                method="POST",
                body={"decision": "approved", "add_whitelist": "robotics_test"},
            )
            self.assertEqual(st, 200)
            self.assertEqual(json.loads(rev_raw)["profile"]["effective_status"], "approved")

        _, _, graph_raw = self._req(f"/api/runs/{run_id}/graph")
        graph = json.loads(graph_raw)
        self.assertGreater(len(graph["nodes"]), 4)

        _, ctype, csv_raw = self._req(f"/api/runs/{run_id}/export?format=csv")
        self.assertIn("text/csv", ctype)
        self.assertIn("platform,handle,display_name", csv_raw)

        # Sorting: ambiguous_first and score_asc
        st, _, amb_raw = self._req(f"/api/runs/{run_id}/profiles?sort=ambiguous_first")
        self.assertEqual(st, 200)
        amb_profiles = json.loads(amb_raw)["profiles"]
        first_non_amb = next((i for i, p in enumerate(amb_profiles) if not p["ambiguity_flags"]), len(amb_profiles))
        last_amb = max((i for i, p in enumerate(amb_profiles) if p["ambiguity_flags"]), default=-1)
        if last_amb != -1:
            self.assertLess(last_amb, first_non_amb)

        st, _, asc_raw = self._req(f"/api/runs/{run_id}/profiles?sort=score_asc")
        self.assertEqual(st, 200)
        asc_scores = [p["score"] for p in json.loads(asc_raw)["profiles"]]
        self.assertEqual(asc_scores, sorted(asc_scores))

        # Bulk review endpoint (min_score=40 then remaining)
        st, _, bulk_hi = self._req(
            f"/api/runs/{run_id}/review/bulk",
            method="POST",
            body={"decision": "approved", "source_status": "review", "min_score": 40},
        )
        self.assertEqual(st, 200)
        self.assertIn("updated_count", json.loads(bulk_hi))

        st, _, bulk_all = self._req(
            f"/api/runs/{run_id}/review/bulk",
            method="POST",
            body={"decision": "approved", "source_status": "review"},
        )
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(bulk_all)["run"]["review_count"], 0)

        # Re-score endpoint with zero additional API calls and clear_overrides=True
        st, _, rescore_raw = self._req(
            f"/api/runs/{run_id}/rescore",
            method="POST",
            body={
                "clear_overrides": True,
                "config": {
                    "platform": "youtube",
                    "mode": "demo",
                    "preset_id": "ai-ml",
                    "whitelist_keywords": preset["whitelist_keywords"],
                    "blacklist_keywords": preset["blacklist_keywords"],
                    "target_domains": preset["target_domains"],
                    "approve_threshold": 30,
                    "review_threshold": 15,
                    "enable_ambiguity_triage": False,
                },
            },
        )
        self.assertEqual(st, 200)
        rescored = json.loads(rescore_raw)
        self.assertEqual(rescored["rescored_count"], len(profiles))
        self.assertGreater(rescored["run"]["approved_count"], 0)

        # Dedupe API check
        st, _, ded_raw = self._req(
            "/api/import-dedupe",
            method="POST",
            body={
                "platform": "instagram",
                "format": "csv",
                "content": "handle,followers,bio\n@a_user,500,open source python\nhttps://instagram.com/A_USER/,500,dup",
            },
        )
        self.assertEqual(st, 200)
        ded = json.loads(ded_raw)
        self.assertEqual(ded["duplicates_removed"], 1)
        self.assertEqual(ded["unique_count"], 1)

    def test_relationship_audit_compare_live_and_snapshots(self) -> None:
        st, _, cmp_raw = self._req(
            "/api/audit/compare",
            method="POST",
            body={
                "platform": "instagram",
                "followers_content": "@alice\n@bob\n",
                "following_content": "@alice\n@charlie\n@brand_acc\n",
                "ignore_handles": ["brand_acc"],
            },
        )
        self.assertEqual(st, 200)
        cmp_res = json.loads(cmp_raw)
        self.assertEqual(cmp_res["stats"]["not_following_back_count"], 1)
        self.assertEqual(cmp_res["not_following_back"][0]["normalized_handle"], "charlie")

        # Save snapshot -> diff against it
        st, _, snap_raw = self._req(
            "/api/audit/snapshots",
            method="POST",
            body={
                "platform": "instagram",
                "account_label": "test_acc",
                "followers": cmp_res["raw_followers"],
                "following": cmp_res["raw_following"],
            },
        )
        self.assertEqual(st, 201)
        snap_id = json.loads(snap_raw)["snapshot"]["id"]

        st, _, list_raw = self._req("/api/audit/snapshots")
        self.assertEqual(st, 200)
        self.assertEqual(len(json.loads(list_raw)["snapshots"]), 1)

        # Live/demo handle audit using saved snapshot where @bob unfollowed
        st, _, diff_raw = self._req(
            "/api/audit/compare",
            method="POST",
            body={
                "platform": "instagram",
                "followers_content": "@alice\n",
                "following_content": "@alice\n@charlie\n",
                "snapshot_id": snap_id,
            },
        )
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(diff_raw)["stats"]["recent_unfollowers_count"], 1)

        # Live/demo handle audit endpoint
        st, _, live_raw = self._req(
            "/api/audit/live",
            method="POST",
            body={"platform": "x", "mode": "demo", "handle": "karpathy_lab"},
        )
        self.assertEqual(st, 200)
        self.assertGreater(json.loads(live_raw)["stats"]["followers_count"], 0)

        st, _, _ = self._req(f"/api/audit/snapshots/{snap_id}", method="DELETE")
        self.assertEqual(st, 200)

    def test_hub_influence_master_export_custom_presets_and_run_delete(self) -> None:
        preset = get_preset("ai-ml")
        # 1) Create custom preset -> visible in /api/meta -> delete it
        st, _, cp_raw = self._req(
            "/api/presets/custom",
            method="POST",
            body={
                "name": "My Robotics Niche",
                "search_query": "robotics ros2",
                "seeds": {"x": ["karpathy_lab"]},
                "whitelist_keywords": ["robotics", "ros2"],
                "blacklist_keywords": ["spam"],
                "target_domains": ["github.com"],
            },
        )
        self.assertEqual(st, 201)
        cp = json.loads(cp_raw)["preset"]
        self.assertTrue(cp["is_custom"])

        st, _, meta_raw = self._req("/api/meta")
        self.assertTrue(any(p["id"] == cp["id"] for p in json.loads(meta_raw)["presets"]))

        st, _, _ = self._req(f"/api/presets/custom/{cp['id']}", method="DELETE")
        self.assertEqual(st, 200)

        # 2) Run two demo discoveries -> check hub_desc sort + cross-run master deduplication + delete
        run_ids = []
        for idx in range(2):
            _, _, r_raw = self._req(
                "/api/runs",
                method="POST",
                body={
                    "auto_start": True,
                    "config": {
                        "platform": "x",
                        "mode": "demo",
                        "preset_id": "ai-ml",
                        "seed_handles": preset["seeds"]["x"][:2],
                        "whitelist_keywords": preset["whitelist_keywords"],
                        "blacklist_keywords": preset["blacklist_keywords"],
                        "target_domains": preset["target_domains"],
                        "workers": 2,
                        "interval_min": 0.05,
                        "interval_max": 0.08,
                        "max_depth": 2,
                        "max_profiles": 12,
                    },
                },
            )
            rid = json.loads(r_raw)["run"]["id"]
            run_ids.append(rid)
            deadline = time.time() + 10.0
            while time.time() < deadline:
                _, _, check = self._req(f"/api/runs/{rid}")
                if json.loads(check)["run"]["status"] == "completed":
                    break
                time.sleep(0.08)

        # Verify hub_desc ordering + in_degree populated
        st, _, hub_raw = self._req(f"/api/runs/{run_ids[0]}/profiles?sort=hub_desc")
        self.assertEqual(st, 200)
        hub_list = json.loads(hub_raw)["profiles"]
        hub_degs = [p["in_degree"] for p in hub_list]
        self.assertEqual(hub_degs, sorted(hub_degs, reverse=True))
        self.assertGreater(max(hub_degs), 0)

        # Cross-run master aggregation must deduplicate overlapping profiles across run_ids[0] and run_ids[1]
        st, _, master_raw = self._req("/api/runs/master?status=approved")
        self.assertEqual(st, 200)
        master = json.loads(master_raw)
        self.assertGreater(master["duplicates_merged"], 0)
        self.assertGreater(master["unique_count"], 0)

        st, ctype, master_csv = self._req("/api/runs/master?status=approved&format=csv")
        self.assertEqual(st, 200)
        self.assertIn("text/csv", ctype)
        self.assertIn("platform,handle,display_name", master_csv)

        # Delete single run then delete all runs
        st, _, _ = self._req(f"/api/runs/{run_ids[0]}", method="DELETE")
        self.assertEqual(st, 200)
        with self.assertRaises(HTTPError) as nf:
            urlopen(f"{self.base}/api/runs/{run_ids[0]}", timeout=3)
        self.assertEqual(nf.exception.code, 404)
        nf.exception.close()

        st, _, del_all_raw = self._req("/api/runs", method="DELETE")
        self.assertEqual(st, 200)
        self.assertGreaterEqual(json.loads(del_all_raw)["deleted_count"], 1)

    def test_security_headers_favicon_and_bad_input_returns_400(self) -> None:
        # Security headers & favicon 200 OK
        with urlopen(f"{self.base}/api/health", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
            self.assertEqual(resp.headers.get("Referrer-Policy"), "no-referrer")
            self.assertIn("default-src 'self'", resp.headers.get("Content-Security-Policy", ""))

        for icon_path in ("/favicon.ico", "/favicon.svg"):
            with urlopen(f"{self.base}{icon_path}", timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("image/svg+xml", resp.headers.get("Content-Type", ""))

        # Malformed query/body params must return 400 (never 500)
        _, _, r_raw = self._req(
            "/api/runs",
            method="POST",
            body={"auto_start": False, "config": {"platform": "x", "mode": "demo"}},
        )
        run_id = json.loads(r_raw)["run"]["id"]

        bad_requests = [
            ("GET", f"/api/runs/{run_id}/logs?limit=abc", None),
            ("POST", "/api/runs", {"auto_start": False, "config": {"workers": "not-an-int"}}),
            ("POST", f"/api/runs/{run_id}/review/bulk", {"decision": "approved", "min_score": "bad"}),
            ("POST", "/api/audit/live", {"platform": "bluesky", "handle": "bsky.app", "limit": "bad"}),
        ]
        for method, path, body in bad_requests:
            data = json.dumps(body).encode("utf-8") if body is not None else None
            headers = {"Content-Type": "application/json"} if data is not None else {}
            req = Request(f"{self.base}{path}", data=data, headers=headers, method=method)
            with self.assertRaises(HTTPError) as ctx_err:
                urlopen(req, timeout=5)
            self.assertEqual(ctx_err.exception.code, 400, f"Expected 400 for {method} {path}")
            ctx_err.exception.close()


if __name__ == "__main__":
    unittest.main()
