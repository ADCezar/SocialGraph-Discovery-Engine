"""Unit tests for handle normalization, weighted scoring, and suffix disambiguation."""

import unittest

from engine.models import DiscoveryConfig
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


if __name__ == "__main__":
    unittest.main()
