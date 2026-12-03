"""Base connector contracts and shared HTTP/exception helpers."""

from __future__ import annotations

from abc import ABC, abstractmethod
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

from engine.models import CredentialSlot


USER_AGENT = "SocialGraph-Discovery-Engine/1.0 (+https://github.com/ADCezar/SocialGraph-Discovery-Engine)"
DEFAULT_TIMEOUT = 10.0


class ConnectorError(Exception):
    """Generic recoverable connector failure."""


class ConnectorAuthError(ConnectorError):
    """Missing, invalid, or unauthorized API credentials."""


class RateLimitError(ConnectorError):
    """Remote API rate limit exceeded."""

    def __init__(self, message: str, retry_after: float = 60.0) -> None:
        super().__init__(message)
        self.retry_after = max(1.0, float(retry_after))


class BaseConnector(ABC):
    """Abstract interface implemented by every platform discovery connector."""

    platform_id: str = "generic"
    display_name: str = "Generic"
    requires_auth: bool = False
    auth_description: str = ""

    def __init__(self) -> None:
        self._thread_local = threading.local()

    @property
    def _session(self) -> requests.Session:
        sess = getattr(self._thread_local, "session", None)
        if sess is None:
            sess = requests.Session()
            sess.headers.update(
                {
                    "User-Agent": USER_AGENT,
                    "Accept": "application/json",
                }
            )
            self._thread_local.session = sess
        return sess

    def _get_json(
        self,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[Any, requests.structures.CaseInsensitiveDict]:
        try:
            resp = self._session.get(
                url,
                params=params,
                headers=headers,
                timeout=DEFAULT_TIMEOUT,
            )
        except requests.RequestException as exc:
            raise ConnectorError(f"Network error calling {self.display_name}: {exc}") from exc

        if resp.status_code == 403:
            body_lower = (resp.text or "").lower()
            rem = resp.headers.get("X-RateLimit-Remaining")
            if rem == "0" or "rate limit" in body_lower or "secondary rate limit" in body_lower:
                retry_after = self._parse_retry_after(resp.headers)
                raise RateLimitError(
                    f"{self.display_name} API rate-limited (HTTP 403), cooldown {int(retry_after)}s.",
                    retry_after=retry_after,
                )
            raise ConnectorAuthError(
                f"{self.display_name} API auth error (HTTP {resp.status_code}): check token permissions."
            )
        if resp.status_code == 401:
            raise ConnectorAuthError(
                f"{self.display_name} API auth error (HTTP {resp.status_code}): check token permissions."
            )
        if resp.status_code == 429:
            retry_after = self._parse_retry_after(resp.headers)
            raise RateLimitError(
                f"{self.display_name} API rate-limited (HTTP 429), cooldown {int(retry_after)}s.",
                retry_after=retry_after,
            )
        if resp.status_code == 404:
            raise ConnectorError(f"Resource not found on {self.display_name} (404).")
        if resp.status_code >= 400:
            raise ConnectorError(
                f"{self.display_name} API returned HTTP {resp.status_code}: {resp.text[:160]}"
            )

        try:
            return resp.json(), resp.headers
        except ValueError as exc:
            raise ConnectorError(f"Invalid JSON from {self.display_name}: {exc}") from exc

    @staticmethod
    def _parse_retry_after(headers: requests.structures.CaseInsensitiveDict) -> float:
        if "retry-after" in headers:
            try:
                return max(5.0, float(headers["retry-after"]))
            except ValueError:
                pass
        for hdr_name in ("x-rate-limit-reset", "x-ratelimit-reset"):
            if hdr_name in headers:
                try:
                    reset_ts = float(headers[hdr_name])
                    return max(5.0, min(900.0, reset_ts - time.time() + 1.0))
                except ValueError:
                    pass
        return 60.0

    @abstractmethod
    def search_seeds(
        self, query: str, limit: int = 5, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        """Discover seed handles for a text search query."""

    @abstractmethod
    def fetch_profile(
        self, handle: str, slot: Optional[CredentialSlot] = None
    ) -> Optional[Dict[str, Any]]:
        """Fetch normalized profile metadata for a given handle."""

    @abstractmethod
    def fetch_following(
        self, handle: str, limit: int = 12, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        """Fetch public outbound connected handles (following/featured/mentioned)."""

    def fetch_followers(
        self, handle: str, limit: int = 100, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        """Fetch public inbound follower handles when supported by the platform API."""
        raise ConnectorError(
            f"{self.display_name} live API does not expose public follower lists; "
            "use Export Diff (official JSON/CSV) or Demo mode."
        )
