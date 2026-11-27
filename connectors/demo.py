"""Deterministic multi-platform Demo Simulator connector (no network calls)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from connectors.base import BaseConnector
from connectors.demo_data import build_platform_demo_graph
from engine.models import CredentialSlot
from engine.scoring import normalize_handle


class DemoConnector(BaseConnector):
    """Simulates multi-platform graph traversal safely with realistic edge overlaps."""

    requires_auth = False
    auth_description = "No credentials required — deterministic offline simulation."

    def __init__(self, platform: str) -> None:
        super().__init__()
        self.platform_id = platform.lower().strip() or "x"
        self.display_name = f"{self.platform_id.upper()} (Demo Simulator)"
        self._graph = build_platform_demo_graph(self.platform_id)

    def search_seeds(
        self, query: str, limit: int = 5, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        terms = [t.strip().lower() for t in query.split() if t.strip()]
        scored: List[tuple[int, str]] = []
        seen_handles = set()
        for node in self._graph.values():
            h = node["handle"]
            if h.lower() in seen_handles:
                continue
            seen_handles.add(h.lower())
            text = f"{node['display_name']} {node['bio']} {h}".lower()
            hits = sum(1 for t in terms if t in text)
            if hits > 0:
                scored.append((hits, h))
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        if scored:
            return [h for _, h in scored[:limit]]
        return [node["handle"] for node in list(self._graph.values())[:limit]]

    def fetch_profile(
        self, handle: str, slot: Optional[CredentialSlot] = None
    ) -> Optional[Dict[str, Any]]:
        norm = normalize_handle(handle, self.platform_id)
        node = self._graph.get(norm)
        if not node:
            return None
        return {
            "platform": self.platform_id,
            "handle": node["handle"],
            "display_name": node["display_name"],
            "bio": node["bio"],
            "followers": node["followers"],
            "following_count": node["following_count"],
            "external_url": node["external_url"],
            "profile_url": node["profile_url"],
        }

    def fetch_following(
        self, handle: str, limit: int = 12, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        norm = normalize_handle(handle, self.platform_id)
        node = self._graph.get(norm)
        if not node:
            return []
        return list(node.get("following", []))[:limit]

    def fetch_followers(
        self, handle: str, limit: int = 100, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        """Compute incoming graph edges plus deterministic fan-only accounts for asymmetric audit demos."""
        norm = normalize_handle(handle, self.platform_id)
        node = self._graph.get(norm)
        if not node:
            return []

        followers: List[str] = []
        seen = set()
        following_norms = {normalize_handle(n, self.platform_id) for n in node.get("following", [])}

        for key, candidate in self._graph.items():
            # Skip aliases pointing to duplicate handles
            cand_norm = normalize_handle(candidate["handle"], self.platform_id)
            if key != cand_norm or cand_norm == norm or cand_norm in seen:
                continue
            cand_following = {
                normalize_handle(n, self.platform_id) for n in candidate.get("following", [])
            }
            if norm in cand_following:
                followers.append(candidate["handle"])
                seen.add(cand_norm)

        # Ensure realistic fan-only nodes (following target without target following back)
        extra_added = 0
        for key, candidate in self._graph.items():
            cand_norm = normalize_handle(candidate["handle"], self.platform_id)
            if key != cand_norm or cand_norm == norm or cand_norm in seen or cand_norm in following_norms:
                continue
            followers.append(candidate["handle"])
            seen.add(cand_norm)
            extra_added += 1
            if extra_added >= 3:
                break

        return followers[:limit]
