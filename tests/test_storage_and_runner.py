"""Integration tests for SQLite WAL concurrency, BFS runner lifecycle, and CredentialPoolManager."""

import json
import os
import tempfile
import time
import unittest
from unittest.mock import MagicMock

from connectors.base import RateLimitError
from connectors.github_conn import GitHubConnector
from engine.credentials import CredentialPoolManager
from engine.models import DiscoveryConfig
from engine.presets import get_preset
from engine.runner import DiscoveryOrchestrator
from storage.db import DiscoveryDatabase


class TestStorageAndRunner(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test.db")
        self.cred_path = os.path.join(self.tmpdir.name, "creds.local.json")
        self.db = DiscoveryDatabase(self.db_path)
        self.pool = CredentialPoolManager(self.cred_path)
        self.orch = DiscoveryOrchestrator(self.db, self.pool)

    def tearDown(self) -> None:
        self.orch.stop_all()
        self.db.close()
        self.tmpdir.cleanup()

    def test_credential_pool_round_robin_cooldown_and_masking(self) -> None:
        s1 = self.pool.add_slot("x", "App-1", "SECRET_TOKEN_1111")
        s2 = self.pool.add_slot("x", "App-2", "SECRET_TOKEN_2222")
        masked = self.pool.list_masked("x")
        self.assertEqual(len(masked), 2)
        self.assertEqual(masked[0]["token_masked"], "****1111")
        self.assertNotIn("SECRET_TOKEN", str(masked))

        a = self.pool.acquire_slot("x")
        b = self.pool.acquire_slot("x")
        self.assertNotEqual(a.id, b.id)

        # Put s1 in cooldown -> acquire_slot must consistently return s2
        self.pool.mark_rate_limited(s1.id, retry_after_sec=30)
        for _ in range(3):
            self.assertEqual(self.pool.acquire_slot("x").id, s2.id)

        self.assertTrue(self.pool.delete_slot(s1.id))
        self.assertEqual(len(self.pool.list_masked("x")), 1)

    def test_multi_worker_bfs_zero_duplicates_and_pause_resume(self) -> None:
        preset = get_preset("ai-ml")
        cfg = DiscoveryConfig(
            platform="x",
            mode="demo",
            preset_id="ai-ml",
            seed_handles=preset["seeds"]["x"],
            whitelist_keywords=preset["whitelist_keywords"],
            blacklist_keywords=preset["blacklist_keywords"],
            target_domains=preset["target_domains"],
            workers=4,
            interval_min=0.05,
            interval_max=0.08,
            max_depth=2,
            max_profiles=20,
        )
        run = self.db.create_run(cfg.to_dict())
        run_id = run["id"]

        self.orch.start_run(run_id)
        time.sleep(0.15)
        paused_run = self.orch.pause_run(run_id)
        self.assertEqual(paused_run["status"], "paused")

        resumed_run = self.orch.resume_run(run_id)
        self.assertEqual(resumed_run["status"], "running")

        deadline = time.time() + 10.0
        while time.time() < deadline:
            cur = self.db.get_run(run_id)
            if cur and cur["status"] in ("completed", "stopped", "error"):
                break
            time.sleep(0.1)

        final_run = self.db.get_run(run_id)
        self.assertEqual(final_run["status"], "completed")
        self.assertGreater(final_run["unique_profiles"], 5)
        self.assertLessEqual(final_run["unique_profiles"], 20)
        self.assertGreater(final_run["duplicates_skipped"], 0)

        profiles = self.db.list_profiles(run_id)
        handles = [p["normalized_handle"] for p in profiles]
        self.assertEqual(len(handles), len(set(handles)))

    def test_has_available_slot_atomic_save_and_crash_recovery(self) -> None:
        s1 = self.pool.add_slot("x", "App-1", "SECRET_TOKEN_1111")
        self.assertTrue(self.pool.has_available_slot("x"))
        # has_available_slot must not increment usage_count
        self.assertEqual(self.pool.list_masked("x")[0]["usage_count"], 0)
        with open(self.cred_path, "r", encoding="utf-8") as fh:
            saved = json.load(fh)
        self.assertEqual(len(saved), 1)

        self.pool.mark_rate_limited(s1.id, retry_after_sec=60)
        self.assertFalse(self.pool.has_available_slot("x"))

        # Simulate stale running run + in_progress frontier item on startup
        cfg = DiscoveryConfig(platform="x", mode="demo", seed_handles=["karpathy_lab"])
        run = self.db.create_run(cfg.to_dict())
        self.db.update_run_status(run["id"], "running")
        self.db.enqueue_frontier(run["id"], "karpathy_lab", "karpathy_lab", depth=0)
        item = self.db.claim_next_frontier(run["id"])
        self.assertIsNotNone(item)

        recovered = self.db.recover_interrupted_runs()
        self.assertEqual(recovered, 1)
        recovered_run = self.db.get_run(run["id"])
        self.assertEqual(recovered_run["status"], "paused")
        claimed_again = self.db.claim_next_frontier(run["id"])
        self.assertIsNotNone(claimed_again)

    def test_github_403_rate_limit_raises_rate_limit_error(self) -> None:
        conn = GitHubConnector()
        mock_resp = MagicMock()
        mock_resp.status_code = 403
        mock_resp.text = '{"message":"API rate limit exceeded"}'
        mock_resp.headers = {
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": str(int(time.time()) + 45),
        }
        mock_sess = MagicMock()
        mock_sess.get.return_value = mock_resp
        conn._thread_local.session = mock_sess

        with self.assertRaises(RateLimitError) as ctx_err:
            conn.fetch_profile("torvalds")
        self.assertGreaterEqual(ctx_err.exception.retry_after, 5.0)


if __name__ == "__main__":
    unittest.main()
