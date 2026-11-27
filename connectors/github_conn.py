"""Official GitHub REST API connector (optional Personal Access Token for 5,000 req/hr)."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from connectors.base import BaseConnector, RateLimitError
from engine.models import CredentialSlot
from engine.scoring import normalize_handle


class GitHubConnector(BaseConnector):
    """Queries public GitHub developer profiles and their following graph."""

    platform_id = "github"
    display_name = "GitHub"
    requires_auth = False
    auth_description = "Works unauthenticated (60 req/hr) or with optional GitHub PATs (5,000 req/hr)."
    BASE_URL = "https://api.github.com"

    @staticmethod
    def _headers(slot: Optional[CredentialSlot]) -> Dict[str, str]:
        hdrs = {"Accept": "application/vnd.github+json"}
        if slot and slot.token:
            hdrs["Authorization"] = f"Bearer {slot.token}"
        return hdrs

    @staticmethod
    def _check_rate_headers(headers: Any) -> None:
        rem = headers.get("X-RateLimit-Remaining")
        if rem is not None and str(rem).isdigit() and int(rem) == 0:
            reset_raw = headers.get("X-RateLimit-Reset")
            wait = 60.0
            if reset_raw and str(reset_raw).isdigit():
                wait = max(5.0, min(900.0, float(reset_raw) - time.time() + 1.0))
            raise RateLimitError("GitHub rate limit exhausted", retry_after=wait)

    def search_seeds(
        self, query: str, limit: int = 5, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        q = (query or "embedded esp32 python").strip()
        data, headers = self._get_json(
            f"{self.BASE_URL}/search/users",
            params={"q": q, "per_page": max(1, min(20, limit))},
            headers=self._headers(slot),
        )
        self._check_rate_headers(headers)
        return [u["login"] for u in data.get("items", []) if u.get("login")][:limit]

    def fetch_profile(
        self, handle: str, slot: Optional[CredentialSlot] = None
    ) -> Optional[Dict[str, Any]]:
        login = normalize_handle(handle, "github")
        if not login:
            return None
        data, headers = self._get_json(
            f"{self.BASE_URL}/users/{login}",
            headers=self._headers(slot),
        )
        self._check_rate_headers(headers)
        blog = str(data.get("blog") or "").strip()
        if blog and not blog.startswith(("http://", "https://")):
            blog = f"https://{blog}"
        bio_parts: List[str] = []
        raw_bio = str(data.get("bio") or "").strip()
        if raw_bio:
            bio_parts.append(raw_bio)
        company = str(data.get("company") or "").strip()
        if company:
            bio_parts.append(f"Company: {company}")
        location = str(data.get("location") or "").strip()
        if location:
            bio_parts.append(f"Location: {location}")
        public_repos = data.get("public_repos")
        if isinstance(public_repos, int) and public_repos > 0:
            bio_parts.append(f"{public_repos} public repos")
        return {
            "platform": "github",
            "handle": str(data.get("login") or login),
            "display_name": str(data.get("name") or data.get("login") or login),
            "bio": " · ".join(bio_parts),
            "followers": data.get("followers"),
            "following_count": data.get("following"),
            "external_url": blog,
            "profile_url": str(data.get("html_url") or f"https://github.com/{login}"),
        }

    def fetch_following(
        self, handle: str, limit: int = 12, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        login = normalize_handle(handle, "github")
        if not login:
            return []
        data, headers = self._get_json(
            f"{self.BASE_URL}/users/{login}/following",
            params={"per_page": max(1, min(30, limit))},
            headers=self._headers(slot),
        )
        self._check_rate_headers(headers)
        if not isinstance(data, list):
            return []
        return [str(u.get("login")) for u in data if isinstance(u, dict) and u.get("login")][:limit]

    def fetch_followers(
        self, handle: str, limit: int = 100, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        login = normalize_handle(handle, "github")
        if not login:
            return []
        data, headers = self._get_json(
            f"{self.BASE_URL}/users/{login}/followers",
            params={"per_page": max(1, min(100, limit))},
            headers=self._headers(slot),
        )
        self._check_rate_headers(headers)
        if not isinstance(data, list):
            return []
        return [str(u.get("login")) for u in data if isinstance(u, dict) and u.get("login")][:limit]
