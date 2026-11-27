"""Unit tests for Followers vs. Following parsing, relationship diffing, and demo asymmetric followers."""

import json
import unittest

from connectors.demo import DemoConnector
from engine.relationships import compare_relationships, export_audit_csv, parse_handle_list


class TestRelationshipsAudit(unittest.TestCase):
    def test_instagram_json_variants_and_compare(self) -> None:
        followers_json = json.dumps(
            [
                {"string_list_data": [{"value": "ana.dev", "timestamp": 1700000001}]},
                {"string_list_data": [{"value": "mihai_iot", "timestamp": 1700000002}]},
                {"string_list_data": [{"value": "fan_only", "timestamp": 1700000003}]},
            ]
        )
        # Mix legacy string_list_data[].value and modern 2025/2026 entry["title"] + href formats
        following_json = json.dumps(
            {
                "relationships_following": [
                    {"title": "ana.dev", "string_list_data": [{"href": "https://www.instagram.com/ana.dev", "timestamp": 1700000010}]},
                    {"string_list_data": [{"value": "mihai_iot", "timestamp": 1700000011}]},
                    {"string_list_data": [{"value": "ghost_unfollower", "timestamp": 1700000012}]},
                    {"title": "nasa_official", "string_list_data": [{"href": "https://www.instagram.com/nasa_official", "timestamp": 1700000013}]},
                ]
            }
        )

        f_rows = parse_handle_list(followers_json, default_platform="instagram")
        g_rows = parse_handle_list(following_json, default_platform="instagram")
        self.assertEqual(len(f_rows), 3)
        self.assertEqual(len(g_rows), 4)

        res = compare_relationships(
            f_rows,
            g_rows,
            ignore_handles=["nasa_official"],
            platform="instagram",
        )
        self.assertEqual(res["stats"]["mutuals_count"], 2)
        self.assertEqual(res["stats"]["fans_only_count"], 1)
        self.assertEqual(res["stats"]["not_following_back_count"], 1)
        self.assertEqual(res["stats"]["ignored_count"], 1)
        self.assertEqual(res["stats"]["follow_back_ratio"], 50.0)
        self.assertEqual(res["not_following_back"][0]["normalized_handle"], "ghost_unfollower")

    def test_plain_handles_csv_and_snapshot_diff(self) -> None:
        prev = parse_handle_list("@user_a\n@user_b\nhttps://instagram.com/user_c/", default_platform="instagram")
        curr = parse_handle_list("handle\nuser_a\nuser_d\n", default_platform="instagram")
        following = parse_handle_list("user_a\nuser_b\n", default_platform="instagram")

        res = compare_relationships(curr, following, previous_followers_rows=prev, platform="instagram")
        unfollowers = {r["normalized_handle"] for r in res["recent_unfollowers"]}
        new_f = {r["normalized_handle"] for r in res["new_followers"]}
        self.assertEqual(unfollowers, {"user_b", "user_c"})
        self.assertEqual(new_f, {"user_d"})

        csv_out = export_audit_csv(
            [{"platform": "instagram", "handle": "=cmd()", "profile_url": "https://instagram.com/x", "timestamp": None}],
            "not_following_back",
        )
        self.assertIn("'=cmd()", csv_out)

    def test_demo_connector_fetch_followers_asymmetry(self) -> None:
        conn = DemoConnector("x")
        following = conn.fetch_following("karpathy_lab", limit=20)
        followers = conn.fetch_followers("karpathy_lab", limit=20)
        self.assertGreater(len(following), 0)
        self.assertGreater(len(followers), 0)
        f_rows = [{"platform": "x", "handle": h} for h in followers]
        g_rows = [{"platform": "x", "handle": h} for h in following]
        diff = compare_relationships(f_rows, g_rows, platform="x")
        self.assertGreater(diff["stats"]["mutuals_count"], 0)
        self.assertGreater(diff["stats"]["fans_only_count"], 0)

    def test_instagram_u_urls_html_export_and_multi_json_merge(self) -> None:
        # 1) HTML export with _u/ links and reserved paths that must be ignored
        html_export = """
        <html><body>
          <a href="https://www.instagram.com/_u/alpha.user">alpha.user</a>
          <a href="https://www.instagram.com/beta_dev/?hl=en">beta_dev</a>
          <a href="https://www.instagram.com/explore/">explore</a>
          <a href="https://www.instagram.com/p/C9xyz/">post</a>
        </body></html>
        """
        html_rows = parse_handle_list(html_export, default_platform="instagram")
        self.assertEqual([r["normalized_handle"] for r in html_rows], ["alpha.user", "beta_dev"])

        # 2) Concatenated multi-file followers_1.json + followers_2.json
        multi_json = (
            json.dumps([{"string_list_data": [{"value": "alpha.user", "timestamp": 1700000100}]}])
            + "\n"
            + json.dumps([{"string_list_data": [{"href": "https://www.instagram.com/_u/gamma.iot", "timestamp": 1700000200}]}])
        )
        merged_rows = parse_handle_list(multi_json, default_platform="instagram")
        self.assertEqual({r["normalized_handle"] for r in merged_rows}, {"alpha.user", "gamma.iot"})


if __name__ == "__main__":
    unittest.main()
