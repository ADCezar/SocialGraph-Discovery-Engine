"""Integration tests for SQLite WAL concurrency, BFS runner lifecycle, and CredentialPoolManager."""

import os
import tempfile
import time
import unittest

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


if __name__ == "__main__":
    unittest.main()
