"""Official Instagram Graph API Business Discovery connector."""

from __future__ import annotations

import re
import threading
from typing import Any, Dict, List, Optional

from connectors.base import BaseConnector, ConnectorAuthError
from engine.models import CredentialSlot
from engine.scoring import normalize_handle


_MENTION_RE = re.compile(r"@([A-Za-z0-9._]{2,30})")


class InstagramConnector(BaseConnector):
    """Queries public Instagram Business/Creator accounts via official Business Discovery API."""

    platform_id = "instagram"
    display_name = "Instagram"
    requires_auth = True
    auth_description = (
        "Requires Meta Graph API Access Token + IG Business User ID (extra ID). "
        "Personal exports can also be deduplicated via the Import & Deduplicate tab."
    )
    BASE_URL = "https://graph.facebook.com/v21.0"

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._bio_cache: Dict[str, str] = {}

    @staticmethod
    def _require_slot(slot: Optional[CredentialSlot]) -> tuple[str, str]:
        if not slot or not slot.token or not slot.extra_id:
            raise ConnectorAuthError(
                "Instagram Business Discovery requires both a Meta Access Token and an IG Business User ID."
            )
        return slot.token, slot.extra_id

    def search_seeds(
        self, query: str, limit: int = 5, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        raise ConnectorAuthError(
            "Instagram Graph API does not offer global keyword user search; please specify exact Business/Creator seed handles or use JSON Export / Demo mode."
        )

    def fetch_profile(
        self, handle: str, slot: Optional[CredentialSlot] = None
    ) -> Optional[Dict[str, Any]]:
        token, ig_user_id = self._require_slot(slot)
        username = normalize_handle(handle, "instagram")
        if not username:
            return None
        fields = (
            f"business_discovery.username({username})"
            "{username,name,biography,followers_count,follows_count,website}"
        )
        data, _ = self._get_json(
            f"{self.BASE_URL}/{ig_user_id}",
            params={"fields": fields, "access_token": token},
        )
        bd = data.get("business_discovery")
        if not isinstance(bd, dict):
            return None
        bio = str(bd.get("biography") or "")
        uname = str(bd.get("username") or username)
        with self._lock:
            self._bio_cache[uname.lower()] = bio
        return {
            "platform": "instagram",
            "handle": uname,
            "display_name": str(bd.get("name") or uname),
            "bio": bio,
            "followers": bd.get("followers_count"),
            "following_count": bd.get("follows_count"),
            "external_url": str(bd.get("website") or ""),
            "profile_url": f"https://www.instagram.com/{uname}/",
        }

    def fetch_following(
        self, handle: str, limit: int = 12, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        """Instagram Graph API restricts following lists; extract mentioned collaborator @handles in bio."""
        username = normalize_handle(handle, "instagram")
        with self._lock:
            bio = self._bio_cache.get(username, "")
        mentions = []
        for match in _MENTION_RE.findall(bio):
            clean = match.lower().rstrip(".")
            if clean and clean != username and clean not in mentions:
                mentions.append(clean)
        return mentions[:limit]
