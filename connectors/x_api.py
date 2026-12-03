"""Official X (Twitter) API v2 connector with bearer token pool & rate-limit handling."""

from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional

from connectors.base import BaseConnector, ConnectorAuthError
from engine.models import CredentialSlot
from engine.scoring import normalize_handle


class XApiConnector(BaseConnector):
    """Queries official X API v2 endpoints using user-provided Bearer Tokens."""

    platform_id = "x"
    display_name = "X / Twitter"
    requires_auth = True
    auth_description = "Requires at least one X API v2 Bearer Token in the API Key Pool."
    BASE_URL = "https://api.x.com/2"

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._id_cache: Dict[str, str] = {}

    @staticmethod
    def _headers(slot: Optional[CredentialSlot]) -> Dict[str, str]:
        if not slot or not slot.token:
            raise ConnectorAuthError("No active X API v2 Bearer Token in the API Key Pool.")
        return {"Authorization": f"Bearer {slot.token}"}

    def search_seeds(
        self, query: str, limit: int = 5, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        hdrs = self._headers(slot)
        q = (query or "open source ai").strip()
        # Official recent search / users lookup fallback
        data, _ = self._get_json(
            f"{self.BASE_URL}/users/search",
            params={"query": q, "max_results": max(1, min(10, limit))},
            headers=hdrs,
        )
        return [u["username"] for u in data.get("data", []) if u.get("username")][:limit]

    def fetch_profile(
        self, handle: str, slot: Optional[CredentialSlot] = None
    ) -> Optional[Dict[str, Any]]:
        hdrs = self._headers(slot)
        username = normalize_handle(handle, "x")
        if not username:
            return None
        data, _ = self._get_json(
            f"{self.BASE_URL}/users/by/username/{username}",
            params={"user.fields": "description,public_metrics,url,entities,name,username"},
            headers=hdrs,
        )
        user = data.get("data")
        if not isinstance(user, dict):
            return None
        uid = str(user.get("id") or "")
        if uid:
            with self._lock:
                self._id_cache[username] = uid
        metrics = user.get("public_metrics") or {}
        ext_url = ""
        entities = user.get("entities") or {}
        url_items = entities.get("url", {}).get("urls") or []
        if url_items:
            ext_url = str(url_items[0].get("expanded_url") or url_items[0].get("url") or "")
        ext_url = ext_url or str(user.get("url") or "")
        uname = str(user.get("username") or username)
        return {
            "platform": "x",
            "handle": uname,
            "display_name": str(user.get("name") or uname),
            "bio": str(user.get("description") or ""),
            "followers": metrics.get("followers_count"),
            "following_count": metrics.get("following_count"),
            "external_url": ext_url,
            "profile_url": f"https://x.com/{uname}",
        }

    def fetch_following(
        self, handle: str, limit: int = 12, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        hdrs = self._headers(slot)
        username = normalize_handle(handle, "x")
        if not username:
            return []
        with self._lock:
            uid = self._id_cache.get(username)
        if not uid:
            prof = self.fetch_profile(username, slot=slot)
            if not prof:
                return []
            with self._lock:
                uid = self._id_cache.get(username)
        if not uid:
            return []
        data, _ = self._get_json(
            f"{self.BASE_URL}/users/{uid}/following",
            params={"max_results": max(5, min(50, limit)), "user.fields": "username"},
            headers=hdrs,
        )
        return [u["username"] for u in data.get("data", []) if u.get("username")][:limit]
