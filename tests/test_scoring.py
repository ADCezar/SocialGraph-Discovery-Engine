"""Unit tests for handle normalization, weighted scoring, and suffix disambiguation."""

import unittest

from unittest.mock import patch

from connectors.demo import DemoConnector
from connectors.github_conn import GitHubConnector
from connectors.youtube import YouTubeConnector
from engine.models import CredentialSlot, DiscoveryConfig
from engine.presets import get_preset, list_presets
from engine.scoring import normalize_handle, score_profile


class TestScoringAndNormalization(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = DiscoveryConfig(
            platform="x",
            whitelist_keywords=["machine learning", "pytorch", "open source", "llm"],
            blacklist_keywords=["giveaway", "crypto scam", "spam"],
            target_domains=["github.com", "huggingface.co"],
            ambiguous_tokens=["alex", "chris", "jordan"],
            disambiguation_suffixes=["ia", "tina", "dev"],
            min_followers=100,
            max_followers=500000,
            approve_threshold=50,
            review_threshold=25,
            hard_reject_blacklist=True,
        )

    def test_normalize_handles_across_platforms(self) -> None:
        self.assertEqual(normalize_handle("https://twitter.com/@Karpathy_Lab?s=20", "x"), "karpathy_lab")
        self.assertEqual(normalize_handle("https://x.com/ml_systems_ro/", "x"), "ml_systems_ro")
        self.assertEqual(normalize_handle("https://www.instagram.com/ai.research.daily/", "instagram"), "ai.research.daily")
        self.assertEqual(normalize_handle("https://youtube.com/@DeepLearningLab", "youtube"), "deeplearninglab")
        self.assertEqual(normalize_handle("https://github.com/espressif", "github"), "espressif")
        self.assertEqual(normalize_handle("https://bsky.app/profile/huggingface.co", "bluesky"), "huggingface.co")

    def test_strong_niche_profile_auto_approved(self) -> None:
        res = score_profile(
            {
                "platform": "x",
                "handle": "ml_systems_ro",
                "display_name": "Applied ML Lab",
                "bio": "Open source machine learning & PyTorch pipelines for LLM inference.",
                "followers": 14200,
                "external_url": "https://github.com/ml-systems-ro",
            },
            self.cfg,
        )
        self.assertEqual(res["status"], "approved")
        self.assertGreaterEqual(res["score"], 50)
        self.assertIn("pytorch", res["matched_whitelist"])
        self.assertIn("github.com", res["matched_domains"])

    def test_ambiguous_unisex_and_suffix_routes_to_review(self) -> None:
        # 1 whitelist hit (+18) + followers (+15) = 33 (>= review_threshold 25), with ambiguous token "alex"
        unisex = score_profile(
            {
                "platform": "x",
                "handle": "alex_builds",
                "display_name": "Alex Weekend Notes",
                "bio": "Sharing small open source demos.",
                "followers": 4500,
            },
            self.cfg,
        )
        self.assertEqual(unisex["status"], "review")
        self.assertTrue(any("alex" in f for f in unisex["ambiguity_flags"]))

        # Base+suffix "alexia" + 1 whitelist hit + domain = 53, still routed to review due to <2 whitelist hits
        suffix_var = score_profile(
            {
                "platform": "x",
                "handle": "alexia_ml",
                "display_name": "Alexia Lab",
                "bio": "Learning pytorch experiments.",
                "external_url": "https://github.com/alexia-lab",
                "followers": 2200,
            },
            self.cfg,
        )
        self.assertEqual(suffix_var["status"], "review")
        self.assertTrue(any("suffix variant" in f for f in suffix_var["ambiguity_flags"]))

        # Base+suffix "christina" ("chris" + "tina") also triggers disambiguation
        chris_var = score_profile(
            {
                "platform": "x",
                "handle": "christina_notes",
                "display_name": "Christina Notes",
                "bio": "Exploring pytorch.",
                "followers": 1200,
            },
            self.cfg,
        )
        self.assertEqual(chris_var["status"], "review")
        self.assertTrue(any("chris+tina" in f for f in chris_var["ambiguity_flags"]))

    def test_blacklist_hard_rejects_even_with_whitelist_hits(self) -> None:
        res = score_profile(
            {
                "platform": "x",
                "handle": "airdrop_ai_scam",
                "display_name": "AI Promo Bot",
                "bio": "Open source machine learning llm crypto scam giveaway!",
                "followers": 80000,
                "external_url": "https://github.com/spam",
            },
            self.cfg,
        )
        self.assertEqual(res["status"], "rejected")
        self.assertIn("crypto scam", res["matched_blacklist"])

    def test_github_enrichment_depth_proximity_and_ambiguity_toggle(self) -> None:
        conn = GitHubConnector()
        payload = {
            "login": "jane_dev",
            "name": "Jane Doe",
            "bio": "",
            "company": "@openai",
            "location": "Zurich",
            "public_repos": 42,
            "followers": 350,
            "following": 20,
            "blog": "janedoe.ai",
            "html_url": "https://github.com/jane_dev",
        }
        with patch.object(conn, "_get_json", return_value=(payload, {})):
            prof = conn.fetch_profile("jane_dev")
        self.assertIn("Company: @openai", prof["bio"])
        self.assertIn("Location: Zurich", prof["bio"])
        self.assertIn("42 public repos", prof["bio"])
        self.assertEqual(prof["external_url"], "https://janedoe.ai")

        # Seed depth=0 gets +20 proximity bonus and +8 personal website bonus
        prof["depth"] = 0
        seed_scored = score_profile(prof, self.cfg)
        self.assertGreaterEqual(seed_scored["score"], 43)
        self.assertTrue(any("depth 0" in r for r in seed_scored["reasons"]))

        # Ambiguity triage can be toggled off explicitly
        cfg_no_amb = DiscoveryConfig(
            platform="x",
            whitelist_keywords=["pytorch", "machine learning"],
            ambiguous_tokens=["alex"],
            disambiguation_suffixes=["ia"],
            min_followers=10,
            approve_threshold=35,
            review_threshold=20,
            enable_ambiguity_triage=False,
        )
        direct_approved = score_profile(
            {
                "platform": "x",
                "handle": "alex_ml_note",
                "display_name": "Alex",
                "bio": "Using pytorch daily",
                "followers": 500,
                "depth": 1,
            },
            cfg_no_amb,
        )
        self.assertEqual(direct_approved["status"], "approved")

    def test_youtube_connector_enrichment_neighbors_and_demo_presets(self) -> None:
        yt = YouTubeConnector()
        slot = CredentialSlot(id="yt1", platform="youtube", label="YT", token="fake-key")

        seed_id = "UCabcdefghijklmnopqrst01"
        neighbor_id = "UCzzzzzzzzzzzzzzzzzzzz02"
        related_id = "UCyyyyyyyyyyyyyyyyyyyy03"

        def fake_yt_get(endpoint, params, ignore_forbidden_reasons=()):
            if endpoint == "channels":
                if params.get("forHandle") == "@fireship":
                    return {
                        "items": [
                            {
                                "id": seed_id,
                                "snippet": {
                                    "customUrl": "@Fireship",
                                    "title": "Fireship",
                                    "description": "High-intensity software tutorials https://fireship.io check @ByteByteGo",
                                },
                                "statistics": {"subscriberCount": "3400000"},
                                "topicDetails": {"topicCategories": ["https://en.wikipedia.org/wiki/Software_engineering"]},
                                "brandingSettings": {"channel": {"keywords": "javascript software developer coding"}},
                            }
                        ]
                    }
                ids_param = str(params.get("id") or "")
                batch_items = []
                if neighbor_id in ids_param:
                    batch_items.append({"id": neighbor_id, "snippet": {"customUrl": "@Computerphile", "title": "Computerphile"}})
                if related_id in ids_param:
                    batch_items.append({"id": related_id, "snippet": {"customUrl": "@TwoMinutePapers", "title": "Two Minute Papers"}})
                return {"items": batch_items}

            if endpoint == "channelSections":
                return {"items": [{"contentDetails": {"channels": [neighbor_id]}}]}
            if endpoint == "subscriptions":
                # Simulate 403 subscriptionForbidden handled silently when ignored
                self.assertIn("subscriptionForbidden", ignore_forbidden_reasons)
                return {}
            if endpoint == "search":
                return {"items": [{"id": {"channelId": related_id}}]}
            return {}

        with patch.object(yt, "_yt_get", side_effect=fake_yt_get):
            prof = yt.fetch_profile("Fireship", slot=slot)
            self.assertIsNotNone(prof)
            self.assertIn("Software engineering", prof["bio"])
            self.assertEqual(prof["external_url"], "https://fireship.io")

            neighbors = yt.fetch_following("Fireship", limit=6, slot=slot)
            self.assertIn("Computerphile", neighbors)
            self.assertIn("ByteByteGo", neighbors)
            self.assertIn("TwoMinutePapers", neighbors)
            self.assertFalse(any(n.startswith("UC") for n in neighbors))

        # Real YouTube preset seeds resolve cleanly in DemoConnector as well
        demo_yt = DemoConnector("youtube")
        indie = get_preset("indie-dev")
        for seed in indie["seeds"]["youtube"]:
            dprof = demo_yt.fetch_profile(seed)
            self.assertIsNotNone(dprof, f"Demo YouTube seed '{seed}' should resolve cleanly")

    def test_all_preset_seeds_resolve_across_all_platforms_in_demo_mode(self) -> None:
        platforms = ("x", "youtube", "instagram", "bluesky", "github")
        connectors = {plat: DemoConnector(plat) for plat in platforms}
        for preset in list_presets():
            for plat in platforms:
                seeds = preset.get("seeds", {}).get(plat, [])
                self.assertGreater(len(seeds), 0, f"{preset['id']}/{plat} should have default seeds")
                for seed in seeds:
                    prof = connectors[plat].fetch_profile(seed)
                    self.assertIsNotNone(
                        prof,
                        f"DemoConnector('{plat}').fetch_profile('{seed}') failed for preset '{preset['id']}'",
                    )


if __name__ == "__main__":
    unittest.main()
