"""Official YouTube Data API v3 connector (uses Google Cloud API Key pool)."""

from __future__ import annotations

import re
import threading
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import unquote

import requests

from connectors.base import (
    DEFAULT_TIMEOUT,
    BaseConnector,
    ConnectorAuthError,
    ConnectorError,
    RateLimitError,
)
from engine.models import CredentialSlot
from engine.scoring import normalize_handle


_URL_RE = re.compile(r"https?://[^\s<>\"')]+")
_YT_HANDLE_RE = re.compile(r"(?:https?://(?:www\.)?youtube\.com/@|@)([A-Za-z0-9._-]{3,40})", re.IGNORECASE)
_YT_CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{20,}$")
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "your", "about", "youtube",
    "channel", "subscribe", "videos", "more", "all", "are", "our", "you", "here",
    "http", "https", "www", "com", "topics", "topic", "official", "learn", "build",
}


class YouTubeConnector(BaseConnector):
    """Discovers and inspects public YouTube channels via the official Data API v3."""

    platform_id = "youtube"
    display_name = "YouTube"
    requires_auth = True
    auth_description = "Requires at least one YouTube Data API v3 Key in the API Key Pool."
    BASE_URL = "https://www.googleapis.com/youtube/v3"

    def __init__(self) -> None:
        super().__init__()
        self._lock = threading.Lock()
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._search_fallback_count = 0

    @staticmethod
    def _require_key(slot: Optional[CredentialSlot]) -> str:
        if not slot or not slot.token:
            raise ConnectorAuthError(
                "No active YouTube Data API v3 Key available in the API Key Pool."
            )
        return slot.token

    def _yt_get(
        self,
        endpoint: str,
        params: Dict[str, Any],
        ignore_forbidden_reasons: Tuple[str, ...] = (),
    ) -> Dict[str, Any]:
        url = f"{self.BASE_URL}/{endpoint}"
        try:
            resp = self._session.get(url, params=params, timeout=DEFAULT_TIMEOUT)
        except requests.RequestException as exc:
            raise ConnectorError(f"Network error calling YouTube: {exc}") from exc

        if resp.status_code == 403:
            reason = ""
            message = resp.text[:180]
            try:
                err_obj = resp.json().get("error", {})
                errs = err_obj.get("errors") or []
                if errs and isinstance(errs[0], dict):
                    reason = str(errs[0].get("reason") or "")
                message = str(err_obj.get("message") or message)
            except ValueError:
                pass
            if reason and reason in ignore_forbidden_reasons:
                return {}
            if reason in ("quotaExceeded", "rateLimitExceeded", "userRateLimitExceeded", "dailyLimitExceeded"):
                raise RateLimitError(f"YouTube API rate/quota limit ({reason}): {message}", retry_after=300.0)
            raise ConnectorAuthError(f"YouTube API error ({reason or '403'}): {message}")

        if resp.status_code == 401:
            raise ConnectorAuthError("YouTube API auth error (HTTP 401): invalid or expired API key.")
        if resp.status_code == 429:
            retry_after = self._parse_retry_after(resp.headers)
            raise RateLimitError(f"YouTube API rate-limited (HTTP 429), cooldown {int(retry_after)}s.", retry_after=retry_after)
        if resp.status_code >= 400:
            raise ConnectorError(f"YouTube API returned HTTP {resp.status_code}: {resp.text[:160]}")

        try:
            return resp.json()
        except ValueError as exc:
            raise ConnectorError(f"Invalid JSON from YouTube: {exc}") from exc

    def _remember_channel_item(self, ch: Dict[str, Any]) -> Dict[str, Any]:
        cid = str(ch.get("id") or "").strip()
        snippet = ch.get("snippet", {})
        custom_url = str(snippet.get("customUrl") or cid).lstrip("@")
        norm_handle = normalize_handle(custom_url or cid, "youtube")
        branding = (ch.get("brandingSettings") or {}).get("channel") or {}
        keywords = str(branding.get("keywords") or "").strip()
        bio = str(snippet.get("description") or "").strip()
        entry = {
            "cid": cid,
            "handle": custom_url or cid,
            "norm": norm_handle,
            "title": str(snippet.get("title") or custom_url or cid),
            "bio": bio,
            "keywords": keywords,
            "item": ch,
        }
        with self._lock:
            if cid:
                self._cache[cid.lower()] = entry
            if norm_handle:
                self._cache[norm_handle] = entry
        return entry

    def _get_cached(self, handle_or_id: str) -> Optional[Dict[str, Any]]:
        key = normalize_handle(handle_or_id, "youtube")
        raw_low = str(handle_or_id or "").strip().lower()
        with self._lock:
            return self._cache.get(key) or self._cache.get(raw_low)

    def search_seeds(
        self, query: str, limit: int = 5, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        api_key = self._require_key(slot)
        q = (query or "engineering tutorials").strip()
        data = self._yt_get(
            "search",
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
        cached = self._get_cached(handle_or_id)
        if cached and cached.get("item"):
            return cached["item"]

        raw = str(handle_or_id or "").strip().lstrip("@")
        if not raw:
            return None

        params: Dict[str, Any] = {
            "part": "snippet,statistics,topicDetails,brandingSettings",
            "key": api_key,
        }
        if _YT_CHANNEL_ID_RE.match(raw):
            params["id"] = raw
        elif cached and cached.get("cid"):
            params["id"] = cached["cid"]
        else:
            clean = normalize_handle(raw, "youtube")
            if not clean:
                return None
            params["forHandle"] = f"@{clean}"

        data = self._yt_get("channels", params=params)
        items = data.get("items") or []
        if not items and "forHandle" in params:
            clean = normalize_handle(raw, "youtube")
            search_data = self._yt_get(
                "search",
                params={"part": "snippet", "type": "channel", "q": clean, "maxResults": 1, "key": api_key},
            )
            s_items = search_data.get("items") or []
            if s_items:
                cid = s_items[0].get("id", {}).get("channelId")
                if cid:
                    data = self._yt_get(
                        "channels",
                        params={"part": "snippet,statistics,topicDetails,brandingSettings", "id": cid, "key": api_key},
                    )
                    items = data.get("items") or []
        if not items:
            return None
        entry = self._remember_channel_item(items[0])
        in_norm = normalize_handle(handle_or_id, "youtube")
        if in_norm and in_norm != entry["norm"]:
            with self._lock:
                self._cache[in_norm] = entry
        return items[0]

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
        raw_bio = str(snippet.get("description") or "").strip()

        topics_raw = (ch.get("topicDetails") or {}).get("topicCategories") or []
        topic_names: List[str] = []
        raw_lower = raw_bio.lower()
        for turl in topics_raw:
            seg = unquote(str(turl).rstrip("/").split("/")[-1]).replace("_", " ").strip()
            if seg and seg.lower() not in raw_lower and seg not in topic_names:
                topic_names.append(seg)

        bio = raw_bio
        if topic_names:
            topics_str = ", ".join(topic_names[:4])
            bio = f"{raw_bio} · Topics: {topics_str}" if raw_bio else f"Topics: {topics_str}"

        url_match = _URL_RE.search(raw_bio)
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
                if custom_url and not _YT_CHANNEL_ID_RE.match(custom_url)
                else f"https://www.youtube.com/channel/{cid}"
            ),
        }

    def _batch_resolve_handles(self, candidates: List[str], api_key: str) -> List[str]:
        """Resolve exact UC... channel IDs to readable @handles in one batch API call."""
        cids = [c for c in candidates if _YT_CHANNEL_ID_RE.match(c)]
        resolved_map: Dict[str, str] = {}
        missing_cids: List[str] = []
        for cid in cids:
            cached = self._get_cached(cid)
            if cached and cached.get("handle"):
                resolved_map[cid] = cached["handle"]
            else:
                missing_cids.append(cid)

        for i in range(0, len(missing_cids), 50):
            batch = missing_cids[i : i + 50]
            data = self._yt_get(
                "channels",
                params={
                    "part": "snippet,statistics,topicDetails,brandingSettings",
                    "id": ",".join(batch),
                    "key": api_key,
                },
            )
            for item in data.get("items", []):
                entry = self._remember_channel_item(item)
                if entry["cid"]:
                    resolved_map[entry["cid"]] = entry["handle"]

        out: List[str] = []
        seen = set()
        for cand in candidates:
            final = resolved_map.get(cand, cand)
            norm = normalize_handle(final, "youtube")
            if norm and norm not in seen:
                seen.add(norm)
                out.append(final)
        return out

    @staticmethod
    def _build_related_query(entry: Dict[str, Any]) -> str:
        kw_raw = str(entry.get("keywords") or "").replace('"', " ")
        tokens = [t for t in re.findall(r"[A-Za-z0-9+#.-]{2,}", kw_raw) if t.lower() not in _STOPWORDS]
        if len(tokens) >= 2:
            return " ".join(tokens[:4])
        text = f"{entry.get('title', '')} {entry.get('bio', '')}"
        words = [w for w in re.findall(r"[A-Za-z0-9+#]{3,}", text) if w.lower() not in _STOPWORDS]
        return " ".join(words[:4]) if words else str(entry.get("title") or "software engineering")

    def fetch_following(
        self, handle: str, limit: int = 12, slot: Optional[CredentialSlot] = None
    ) -> List[str]:
        """Discover connected channels via sections, public subscriptions, bio mentions, and related search."""
        api_key = self._require_key(slot)
        cached = self._get_cached(handle)
        if not cached:
            ch = self._resolve_channel(handle, api_key)
            if not ch:
                return []
            cached = self._get_cached(handle) or self._remember_channel_item(ch)

        cid = cached.get("cid") or ""
        if not cid:
            return []

        raw_neighbors: List[str] = []
        seen_raw = {cid.lower(), cached.get("norm", "")}

        def _add_candidate(cand: str) -> None:
            clean = str(cand or "").strip().lstrip("@")
            low = normalize_handle(clean, "youtube")
            if not clean or not low or low in seen_raw or clean.lower() in seen_raw:
                return
            seen_raw.add(low)
            seen_raw.add(clean.lower())
            raw_neighbors.append(clean)

        # 1) Featured / recommended channels from channelSections (1 unit)
        sec_data = self._yt_get(
            "channelSections",
            params={"part": "contentDetails", "channelId": cid, "key": api_key},
        )
        for sec in sec_data.get("items", []):
            for target_cid in sec.get("contentDetails", {}).get("channels") or []:
                _add_candidate(target_cid)

        # 2) Public channel subscriptions (1 unit; skip silently if subscriptionForbidden)
        if len(raw_neighbors) < limit:
            sub_data = self._yt_get(
                "subscriptions",
                params={
                    "part": "snippet",
                    "channelId": cid,
                    "maxResults": max(1, min(20, limit)),
                    "key": api_key,
                },
                ignore_forbidden_reasons=("subscriptionForbidden",),
            )
            for item in sub_data.get("items", []):
                target_cid = (item.get("snippet") or {}).get("resourceId", {}).get("channelId")
                if target_cid:
                    _add_candidate(target_cid)

        # 3) Explicit YouTube @handles mentioned in channel bio (0 units)
        bio_text = str(cached.get("bio") or "")
        for m in _YT_HANDLE_RE.finditer(bio_text):
            _add_candidate(m.group(1))

        # 4) Quota-safe related-channel search fallback (bounded to max 6 calls per run)
        if len(raw_neighbors) < 3:
            should_search = False
            with self._lock:
                if self._search_fallback_count < 6:
                    self._search_fallback_count += 1
                    should_search = True
            if should_search:
                rel_q = self._build_related_query(cached)
                rel_data = self._yt_get(
                    "search",
                    params={
                        "part": "snippet",
                        "type": "channel",
                        "q": rel_q,
                        "maxResults": max(1, min(10, limit)),
                        "key": api_key,
                    },
                )
                for item in rel_data.get("items", []):
                    target_cid = item.get("id", {}).get("channelId")
                    if target_cid:
                        _add_candidate(target_cid)

        trimmed = raw_neighbors[:limit]
        return self._batch_resolve_handles(trimmed, api_key)[:limit]
