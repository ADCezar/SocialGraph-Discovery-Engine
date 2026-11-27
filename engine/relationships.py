"""Followers vs. Following relationship diffing, Instagram/CSV parsing, and snapshot comparison."""

from __future__ import annotations

import csv
import io
import json
import re
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from engine.scoring import build_profile_url, normalize_handle


_IG_RESERVED_PATHS = {
    "p",
    "reel",
    "reels",
    "explore",
    "accounts",
    "stories",
    "direct",
    "about",
    "legal",
    "developer",
}
_IG_HTML_HREF_RE = re.compile(
    r"""href=["']https?://(?:www\.)?instagram\.com/(?:_u/)?([A-Za-z0-9._]+)/?(?:\?[^"']*)?["']""",
    re.IGNORECASE,
)


def _safe_csv_cell(val: Any) -> str:
    text = "" if val is None else str(val)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def _pick_handle(row: Dict[str, Any]) -> str:
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for key in ("handle", "username", "normalized_handle", "user", "account", "value", "profile_url", "href", "url"):
        val = lowered.get(key)
        if val is not None and str(val).strip():
            return str(val).strip()
    return ""


def _parse_ig_entry_list(entries: List[Any], platform: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        title = str(entry.get("title") or "").strip()
        slist = entry.get("string_list_data")
        if isinstance(slist, list) and slist:
            for item in slist:
                if not isinstance(item, dict):
                    continue
                raw_val = str(item.get("value") or title or item.get("href") or "").strip()
                href = str(item.get("href") or "").strip()
                ts = item.get("timestamp")
                norm = normalize_handle(raw_val or href, platform)
                if norm:
                    rows.append(
                        {
                            "platform": platform,
                            "handle": raw_val.lstrip("@") or norm,
                            "normalized_handle": norm,
                            "profile_url": build_profile_url(platform, norm, href),
                            "timestamp": int(ts) if isinstance(ts, (int, float)) else None,
                        }
                    )
        elif title:
            norm = normalize_handle(title, platform)
            if norm:
                rows.append(
                    {
                        "platform": platform,
                        "handle": title.lstrip("@") or norm,
                        "normalized_handle": norm,
                        "profile_url": build_profile_url(platform, norm),
                        "timestamp": None,
                    }
                )
    return rows


def _dedupe_rows(rows: List[Dict[str, Any]], platform: str) -> List[Dict[str, Any]]:
    seen: Dict[str, Dict[str, Any]] = {}
    for item in rows:
        norm = normalize_handle(str(item.get("normalized_handle") or item.get("handle") or ""), platform)
        if not norm:
            continue
        if norm not in seen:
            seen[norm] = {
                "platform": str(item.get("platform") or platform).lower(),
                "handle": str(item.get("handle") or norm).lstrip("@") or norm,
                "normalized_handle": norm,
                "profile_url": build_profile_url(platform, norm, str(item.get("profile_url") or "")),
                "timestamp": item.get("timestamp"),
            }
        elif seen[norm].get("timestamp") is None and item.get("timestamp") is not None:
            seen[norm]["timestamp"] = item.get("timestamp")
    return list(seen.values())


def _extract_json_rows(parsed: Any, plat: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if isinstance(parsed, dict):
        if isinstance(parsed.get("relationships_following"), list):
            return _parse_ig_entry_list(parsed["relationships_following"], plat)
        if isinstance(parsed.get("relationships_followers"), list):
            return _parse_ig_entry_list(parsed["relationships_followers"], plat)
        for key in ("followers", "following", "profiles", "items", "accounts", "data"):
            if isinstance(parsed.get(key), list):
                parsed = parsed[key]
                break
    if isinstance(parsed, list):
        if parsed and isinstance(parsed[0], dict) and ("string_list_data" in parsed[0] or "title" in parsed[0]):
            return _parse_ig_entry_list(parsed, plat)
        for item in parsed:
            if isinstance(item, str):
                norm = normalize_handle(item, plat)
                if norm:
                    rows.append(
                        {
                            "platform": plat,
                            "handle": item.lstrip("@"),
                            "normalized_handle": norm,
                            "profile_url": build_profile_url(plat, norm),
                            "timestamp": None,
                        }
                    )
            elif isinstance(item, dict):
                raw_h = _pick_handle(item)
                norm = normalize_handle(raw_h, plat)
                if norm:
                    rows.append(
                        {
                            "platform": str(item.get("platform") or plat).lower(),
                            "handle": raw_h.lstrip("@") or norm,
                            "normalized_handle": norm,
                            "profile_url": build_profile_url(plat, norm, str(item.get("profile_url") or "")),
                            "timestamp": item.get("timestamp"),
                        }
                    )
    return rows


def parse_handle_list(
    content: str, fmt: str = "auto", default_platform: str = "instagram"
) -> List[Dict[str, Any]]:
    """Parse Instagram JSON/HTML archives (single or concatenated multi-file), CSV exports, or handle lists."""
    text = str(content or "").strip()
    if not text:
        return []
    plat = str(default_platform or "instagram").lower().strip()
    detected = fmt.lower().strip()

    # Handle Instagram / social HTML exports cleanly
    if detected == "html" or (detected == "auto" and (text.startswith("<") or ("href=" in text and "instagram.com/" in text))):
        rows: List[Dict[str, Any]] = []
        for match in _IG_HTML_HREF_RE.finditer(text):
            raw_seg = match.group(1).strip()
            norm = normalize_handle(raw_seg, plat)
            if norm and norm not in _IG_RESERVED_PATHS:
                rows.append(
                    {
                        "platform": plat,
                        "handle": raw_seg.lstrip("@") or norm,
                        "normalized_handle": norm,
                        "profile_url": build_profile_url(plat, norm),
                        "timestamp": None,
                    }
                )
        if rows:
            return _dedupe_rows(rows, plat)

    if detected == "auto":
        detected = "json" if text.startswith(("{", "[")) else "text"

    rows = []
    if detected == "json":
        try:
            chunks = [json.loads(text)]
        except json.JSONDecodeError:
            decoder = json.JSONDecoder()
            chunks = []
            idx = 0
            length = len(text)
            while idx < length:
                while idx < length and text[idx].isspace():
                    idx += 1
                if idx >= length:
                    break
                obj, next_idx = decoder.raw_decode(text, idx)
                chunks.append(obj)
                idx = next_idx
        for chunk in chunks:
            rows.extend(_extract_json_rows(chunk, plat))
        return _dedupe_rows(rows, plat)

    # Try CSV with recognized header row first; fallback to plain line-by-line handles
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    first_tokens = {tok.strip().lower() for tok in lines[0].split(",")}
    known_headers = {"handle", "username", "user", "account", "profile_url", "url", "value", "href"}
    if first_tokens & known_headers and len(lines) > 1:
        reader = csv.DictReader(io.StringIO(text))
        for raw_row in reader:
            raw_h = _pick_handle(raw_row)
            norm = normalize_handle(raw_h, plat)
            if not norm:
                continue
            vals_lower = {str(v or "").strip().lower() for k, v in raw_row.items() if k and str(v or "").strip()}
            if norm in known_headers and vals_lower <= known_headers:
                continue
            row_plat = str(raw_row.get("platform") or plat).strip().lower()
            rows.append(
                {
                    "platform": row_plat,
                    "handle": raw_h.lstrip("@") or norm,
                    "normalized_handle": norm,
                    "profile_url": build_profile_url(row_plat, norm, str(raw_row.get("profile_url") or "")),
                    "timestamp": None,
                }
            )
        return _dedupe_rows(rows, plat)

    for ln in lines:
        token = ln.split(",")[0].strip().strip('"')
        norm = normalize_handle(token, plat)
        if norm:
            rows.append(
                {
                    "platform": plat,
                    "handle": token.lstrip("@") or norm,
                    "normalized_handle": norm,
                    "profile_url": build_profile_url(plat, norm),
                    "timestamp": None,
                }
            )
    return _dedupe_rows(rows, plat)


def compare_relationships(
    followers_rows: List[Dict[str, Any]],
    following_rows: List[Dict[str, Any]],
    ignore_handles: Optional[List[str]] = None,
    previous_followers_rows: Optional[List[Dict[str, Any]]] = None,
    platform: str = "instagram",
) -> Dict[str, Any]:
    """Compare followers vs. following sets, honoring ignore lists and optional previous snapshot diff."""
    plat = str(platform or "instagram").lower().strip()
    followers_clean = _dedupe_rows(followers_rows, plat)
    following_clean = _dedupe_rows(following_rows, plat)

    ignored_set: Set[str] = {
        normalize_handle(str(h), plat) for h in (ignore_handles or []) if normalize_handle(str(h), plat)
    }

    followers_map = {r["normalized_handle"]: r for r in followers_clean}
    following_map = {r["normalized_handle"]: r for r in following_clean}

    mutual_keys = sorted(set(followers_map) & set(following_map))
    fans_keys = sorted(set(followers_map) - set(following_map))
    not_back_all = sorted(set(following_map) - set(followers_map))
    not_back_keys = [k for k in not_back_all if k not in ignored_set]
    ignored_keys = [k for k in not_back_all if k in ignored_set]

    recent_unfollowers: List[Dict[str, Any]] = []
    new_followers: List[Dict[str, Any]] = []
    if previous_followers_rows is not None:
        prev_clean = _dedupe_rows(previous_followers_rows, plat)
        prev_map = {r["normalized_handle"]: r for r in prev_clean}
        unfollowed_keys = sorted(set(prev_map) - set(followers_map))
        new_keys = sorted(set(followers_map) - set(prev_map))
        recent_unfollowers = [prev_map[k] for k in unfollowed_keys]
        new_followers = [followers_map[k] for k in new_keys]

    following_count = len(following_map)
    mutual_count = len(mutual_keys)
    ratio = round((mutual_count / following_count) * 100.0, 1) if following_count else 0.0

    return {
        "platform": plat,
        "generated_at": time.time(),
        "stats": {
            "followers_count": len(followers_map),
            "following_count": following_count,
            "mutuals_count": mutual_count,
            "not_following_back_count": len(not_back_keys),
            "fans_only_count": len(fans_keys),
            "ignored_count": len(ignored_keys),
            "follow_back_ratio": ratio,
            "recent_unfollowers_count": len(recent_unfollowers),
            "new_followers_count": len(new_followers),
        },
        "not_following_back": [following_map[k] for k in not_back_keys],
        "fans_only": [followers_map[k] for k in fans_keys],
        "mutuals": [following_map[k] for k in mutual_keys],
        "ignored_matches": [following_map[k] for k in ignored_keys],
        "recent_unfollowers": recent_unfollowers,
        "new_followers": new_followers,
        "raw_followers": followers_clean,
        "raw_following": following_clean,
    }


def export_audit_csv(rows: List[Dict[str, Any]], category: str) -> str:
    """Export one relationship audit subset into formula-safe CSV."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["category", "platform", "handle", "profile_url", "timestamp"])
    for item in rows:
        writer.writerow(
            [
                _safe_csv_cell(category),
                _safe_csv_cell(item.get("platform", "")),
                _safe_csv_cell(item.get("handle", "")),
                _safe_csv_cell(item.get("profile_url", "")),
                "" if item.get("timestamp") is None else item.get("timestamp"),
            ]
        )
    return buf.getvalue()
