"""Official YouTube Data API v3 connector (uses Google Cloud API Key pool)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from connectors.base import BaseConnector, ConnectorAuthError
from engine.models import CredentialSlot
from engine.scoring import normalize_handle


_URL_RE = re.compile(r"https?://[^\s<>\"')]+")


class YouTubeConnector(BaseConnector):
    """Discovers and inspects public YouTube channels via the official Data API v3."""

    platform_id = "youtube"
    display_name = "YouTube"
    requires_auth = True
    auth_description = "Requires at least one YouTube Data API v3 Key in the API Key Pool."
    BASE_URL = "https://www.googleapis.com/youtube/v3"

    @staticmethod
    def _require_key(slot: Optional[CredentialSlot]) -> str:
        if not slot or not slot.token:
            raise ConnectorAuthError(
                "No active YouTube Data API v3 Key available in the API Key Pool."
            )
        return slot.token

    def search_seeds(
        self, query: str, limit: int = 5, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        api_key = self._require_key(slot)
        q = (query or "engineering tutorials").strip()
        data, _ = self._get_json(
            f"{self.BASE_URL}/search",
            params={
                "part": "snippet",
                "type": "channel",
                "q": q,
                "maxResults": max(1, min(20, limit)),
                "key": api_key,
            },
        )
        ids: List[str] = []
        for item in data.get("items", []):
            cid = item.get("id", {}).get("channelId")
            if cid:
                ids.append(cid)
        return ids[:limit]

    def _resolve_channel(self, handle_or_id: str, api_key: str) -> Optional[Dict[str, Any]]:
        clean = normalize_handle(handle_or_id, "youtube")
        if not clean:
            return None
        params: Dict[str, Any] = {"part": "snippet,statistics", "key": api_key}
        if clean.startswith("uc") and len(clean) >= 20:
            params["id"] = handle_or_id
        else:
            params["forHandle"] = f"@{clean}"

        data, _ = self._get_json(f"{self.BASE_URL}/channels", params=params)
        items = data.get("items") or []
        if not items and "forHandle" in params:
            # Fallback to channel search by name/handle
            search_data, _ = self._get_json(
                f"{self.BASE_URL}/search",
                params={"part": "snippet", "type": "channel", "q": clean, "maxResults": 1, "key": api_key},
            )
            s_items = search_data.get("items") or []
            if s_items:
                cid = s_items[0].get("id", {}).get("channelId")
                if cid:
                    data, _ = self._get_json(
                        f"{self.BASE_URL}/channels",
                        params={"part": "snippet,statistics", "id": cid, "key": api_key},
                    )
                    items = data.get("items") or []
        return items[0] if items else None

    def fetch_profile(
        self, handle: str, slot: Optional[CredentialSlot] = None
    ) -> Optional[Dict[str, Any]]:
        api_key = self._require_key(slot)
        ch = self._resolve_channel(handle, api_key)
        if not ch:
            return None
        snippet = ch.get("snippet", {})
        stats = ch.get("statistics", {})
        cid = str(ch.get("id") or "")
        custom_url = str(snippet.get("customUrl") or cid).lstrip("@")
        bio = str(snippet.get("description") or "")
        url_match = _URL_RE.search(bio)
        subs_raw = stats.get("subscriberCount")
        followers = int(subs_raw) if subs_raw is not None and str(subs_raw).isdigit() else None
        return {
            "platform": "youtube",
            "handle": custom_url or cid,
            "display_name": str(snippet.get("title") or custom_url),
            "bio": bio,
            "followers": followers,
            "following_count": None,
            "external_url": url_match.group(0).rstrip(".,;:") if url_match else "",
            "profile_url": (
                f"https://www.youtube.com/@{custom_url}"
                if custom_url and not custom_url.startswith("UC")
                else f"https://www.youtube.com/channel/{cid}"
            ),
            "_channel_id": cid,
        }

    def fetch_following(
        self, handle: str, limit: int = 12, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        """Discover featured/recommended channels exposed on the channel's sections."""
        api_key = self._require_key(slot)
        ch = self._resolve_channel(handle, api_key)
        if not ch:
            return []
        cid = ch.get("id")
        if not cid:
            return []
        data, _ = self._get_json(
            f"{self.BASE_URL}/channelSections",
            params={"part": "contentDetails", "channelId": cid, "key": api_key},
        )
        neighbors: List[str] = []
        for sec in data.get("items", []):
            channels = sec.get("contentDetails", {}).get("channels") or []
            for target_cid in channels:
                if target_cid != cid and target_cid not in neighbors:
                    neighbors.append(target_cid)
        return neighbors[:limit]
