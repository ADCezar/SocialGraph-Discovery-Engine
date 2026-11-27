"""Official public AT Protocol connector for Bluesky (no API key required)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from connectors.base import BaseConnector
from engine.models import CredentialSlot
from engine.scoring import normalize_handle


_URL_RE = re.compile(r"https?://[^\s<>\"')]+")


class BlueskyConnector(BaseConnector):
    """Connects directly to public Bluesky XRPC endpoints without authentication."""

    platform_id = "bluesky"
    display_name = "Bluesky"
    requires_auth = False
    auth_description = "Uses public AT Protocol endpoints (no API key or cookies required)."
    BASE_URL = "https://public.api.bsky.app/xrpc"

    def search_seeds(
        self, query: str, limit: int = 5, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        q = (query or "open source ai").strip()
        data, _ = self._get_json(
            f"{self.BASE_URL}/app.bsky.actor.searchActors",
            params={"q": q, "limit": max(1, min(25, limit))},
        )
        return [actor["handle"] for actor in data.get("actors", []) if actor.get("handle")][:limit]

    def fetch_profile(
        self, handle: str, slot: Optional[CredentialSlot] = None
    ) -> Optional[Dict[str, Any]]:
        actor = normalize_handle(handle, "bluesky")
        if not actor:
            return None
        data, _ = self._get_json(
            f"{self.BASE_URL}/app.bsky.actor.getProfile",
            params={"actor": actor},
        )
        bio = str(data.get("description") or "")
        url_match = _URL_RE.search(bio)
        ext_url = url_match.group(0).rstrip(".,;:") if url_match else ""
        norm = str(data.get("handle") or actor).lower()
        return {
            "platform": "bluesky",
            "handle": norm,
            "display_name": str(data.get("displayName") or norm),
            "bio": bio,
            "followers": data.get("followersCount"),
            "following_count": data.get("followsCount"),
            "external_url": ext_url,
            "profile_url": f"https://bsky.app/profile/{norm}",
        }

    def fetch_following(
        self, handle: str, limit: int = 12, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        actor = normalize_handle(handle, "bluesky")
        if not actor:
            return []
        data, _ = self._get_json(
            f"{self.BASE_URL}/app.bsky.graph.getFollows",
            params={"actor": actor, "limit": max(1, min(50, limit))},
        )
        return [
            str(follow.get("handle"))
            for follow in data.get("follows", [])
            if follow.get("handle")
        ][:limit]

    def fetch_followers(
        self, handle: str, limit: int = 100, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        actor = normalize_handle(handle, "bluesky")
        if not actor:
            return []
        data, _ = self._get_json(
            f"{self.BASE_URL}/app.bsky.graph.getFollowers",
            params={"actor": actor, "limit": max(1, min(100, limit))},
        )
        return [
            str(follower.get("handle"))
            for follower in data.get("followers", [])
            if follower.get("handle")
        ][:limit]
