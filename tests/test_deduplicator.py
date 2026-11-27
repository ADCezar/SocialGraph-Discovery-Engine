"""Unit tests for CSV/JSON import, deduplication, Instagram export parsing, and CSV safety."""

import json
import unittest

from engine.deduplicator import deduplicate_and_filter, export_profiles_csv
from engine.models import DiscoveryConfig


class TestDeduplicator(unittest.TestCase):
    def setUp(self) -> None:
        self.cfg = DiscoveryConfig(
            platform="x",
            whitelist_keywords=["open source", "python", "ai", "embedded"],
            blacklist_keywords=["giveaway", "spam"],
            target_domains=["github.com"],
            min_followers=10,
            max_followers=1000000,
        )

    def test_messy_csv_deduplicates_variants_and_merges_fields(self) -> None:
        csv_text = "\n".join(
            [
                "Twitter Profile URL,Link URL,Follower Count,Display Name,Bio",
                "https://twitter.com/@ml_systems_ro?s=19,https://github.com/ml-systems-ro,14200,Applied ML,Open source python ai systems",
                "https://x.com/ML_SYSTEMS_RO/,,,Applied ML,",
                "@esp32_makers,https://github.com/esp32,25.5K,ESP32 Makers,Embedded python hardware builds",
                "https://x.com/esp32_makers/,,25500,,",
                "@promo_spam_bot,,1000,Spammer,Free giveaway spam!",
            ]
        )
        res = deduplicate_and_filter(csv_text, fmt="csv", default_platform="x", config=self.cfg)
        self.assertEqual(res["rows_read"], 5)
        self.assertEqual(res["unique_count"], 3)
        self.assertEqual(res["duplicates_removed"], 2)
        self.assertGreaterEqual(res["approved_count"], 2)
        self.assertEqual(res["rejected_count"], 1)

    def test_instagram_official_export_json(self) -> None:
        ig_json = json.dumps(
            {
                "relationships_following": [
                    {"string_list_data": [{"value": "esp32.makers", "href": "https://www.instagram.com/esp32.makers"}]},
                    {"string_list_data": [{"value": "ESP32.MAKERS", "href": "https://www.instagram.com/esp32.makers"}]},
                    {"string_list_data": [{"value": "robotics_cad", "href": "https://www.instagram.com/robotics_cad"}]},
                ]
            }
        )
        res = deduplicate_and_filter(ig_json, fmt="json", default_platform="instagram", config=self.cfg)
        self.assertEqual(res["rows_read"], 3)
        self.assertEqual(res["unique_count"], 2)
        self.assertEqual(res["duplicates_removed"], 1)
        self.assertTrue(all(p["platform"] == "instagram" for p in res["profiles"]))

    def test_csv_formula_injection_neutralized(self) -> None:
        csv_out = export_profiles_csv(
            [
                {
                    "platform": "x",
                    "handle": "formula_user",
                    "display_name": "=CMD|'/C calc'!A0",
                    "score": 40,
                    "status": "review",
                    "followers": 100,
                    "external_url": "",
                    "profile_url": "https://x.com/formula_user",
                    "matched_whitelist": ["python"],
                    "ambiguity_flags": [],
                    "bio": "+1+1 malicious cell",
                }
            ]
        )
        self.assertIn("'=CMD|'/C calc'!A0", csv_out)
        self.assertIn("'+1+1 malicious cell", csv_out)


if __name__ == "__main__":
    unittest.main()
