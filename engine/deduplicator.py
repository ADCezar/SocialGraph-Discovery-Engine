"""Import, normalize, deduplicate, score, and safely export CSV/JSON profile lists."""

from __future__ import annotations

import csv
import io
import json
from typing import Any, Dict, List, Optional, Tuple

from engine.models import DiscoveryConfig
from engine.scoring import build_profile_url, normalize_handle, score_profile


CSV_HEADERS = [
    "platform",
    "handle",
    "display_name",
    "score",
    "status",
    "followers",
    "external_url",
    "profile_url",
    "matched_whitelist",
    "ambiguity_flags",
    "bio",
]


def _safe_csv_cell(val: Any) -> str:
    """Neutralize spreadsheet formula injection (=, +, -, @ at start of free-text cells)."""
    text = "" if val is None else str(val)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def export_profiles_csv(profiles: List[Dict[str, Any]]) -> str:
    """Serialize profile dictionaries into a sanitized RFC-4180 CSV string."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(CSV_HEADERS)
    for item in profiles:
        wl = ", ".join(item.get("matched_whitelist") or [])
        flags = "; ".join(item.get("ambiguity_flags") or [])
        status = item.get("review_override") or item.get("status") or "review"
        writer.writerow(
            [
                _safe_csv_cell(item.get("platform", "")),
                _safe_csv_cell(item.get("handle", "")),
                _safe_csv_cell(item.get("display_name", "")),
                item.get("score", 0),
                _safe_csv_cell(status),
                "" if item.get("followers") is None else item.get("followers"),
                _safe_csv_cell(item.get("external_url", "")),
                _safe_csv_cell(item.get("profile_url", "")),
                _safe_csv_cell(wl),
                _safe_csv_cell(flags),
                _safe_csv_cell(item.get("bio", "")),
            ]
        )
    return buf.getvalue()


def _parse_int(value: Any) -> Optional[int]:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    text = str(value).strip().upper().replace(",", "").replace(" ", "")
    try:
        if text.endswith("K"):
            return int(float(text[:-1]) * 1_000)
        if text.endswith("M"):
            return int(float(text[:-1]) * 1_000_000)
        return int(float(text))
    except ValueError:
        return None


def _pick_field(row: Dict[str, Any], candidates: Tuple[str, ...]) -> Any:
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for name in candidates:
        if name in lowered and str(lowered[name]).strip() != "":
            return lowered[name]
    return None


def _parse_csv_rows(content: str, default_platform: str) -> List[Dict[str, Any]]:
    text = content.strip()
    if not text:
        return []
    reader = csv.DictReader(io.StringIO(text))
    rows: List[Dict[str, Any]] = []
    if reader.fieldnames:
        for raw_row in reader:
            raw_handle = _pick_field(
                raw_row,
                ("handle", "username", "user", "account", "twitter profile url", "profile_url", "url"),
            )
            if not raw_handle:
                continue
            plat = str(_pick_field(raw_row, ("platform", "network", "source")) or default_platform).lower()
            rows.append(
                {
                    "platform": plat,
                    "handle": str(raw_handle).strip(),
                    "display_name": str(_pick_field(raw_row, ("display_name", "name", "title")) or "").strip(),
                    "bio": str(_pick_field(raw_row, ("bio", "description", "about")) or "").strip(),
                    "followers": _parse_int(_pick_field(raw_row, ("followers", "follower count", "subscribers"))),
                    "external_url": str(_pick_field(raw_row, ("external_url", "link url", "website", "link")) or "").strip(),
                    "profile_url": str(_pick_field(raw_row, ("profile_url", "twitter profile url")) or "").strip(),
                }
            )
    return rows


def _parse_json_rows(content: str, default_platform: str) -> List[Dict[str, Any]]:
    data = json.loads(content)
    rows: List[Dict[str, Any]] = []

    # Instagram official data export structure: {"relationships_following": [{"string_list_data": [{"value": "...", "href": "..."}]}]}
    if isinstance(data, dict):
        if "relationships_following" in data and isinstance(data["relationships_following"], list):
            for entry in data["relationships_following"]:
                slist = entry.get("string_list_data") or []
                for item in slist:
                    val = item.get("value") or item.get("href")
                    if val:
                        rows.append(
                            {
                                "platform": "instagram",
                                "handle": str(val),
                                "display_name": "",
                                "bio": "",
                                "followers": None,
                                "external_url": "",
                                "profile_url": str(item.get("href") or ""),
                            }
                        )
            return rows
        for key in ("profiles", "items", "accounts", "data"):
            if isinstance(data.get(key), list):
                data = data[key]
                break

    if not isinstance(data, list):
        return rows

    for item in data:
        if isinstance(item, str):
            rows.append({"platform": default_platform, "handle": item})
            continue
        if not isinstance(item, dict):
            continue
        raw_handle = _pick_field(
            item,
            ("handle", "username", "normalized_handle", "user", "profile_url", "url"),
        )
        if not raw_handle:
            continue
        plat = str(item.get("platform") or default_platform).lower()
        rows.append(
            {
                "platform": plat,
                "handle": str(raw_handle),
                "display_name": str(item.get("display_name") or item.get("name") or "").strip(),
                "bio": str(item.get("bio") or item.get("description") or "").strip(),
                "followers": _parse_int(item.get("followers")),
                "external_url": str(item.get("external_url") or item.get("website") or "").strip(),
                "profile_url": str(item.get("profile_url") or "").strip(),
            }
        )
    return rows


def deduplicate_and_filter(
    content: str,
    fmt: str = "auto",
    default_platform: str = "x",
    config: Optional[DiscoveryConfig] = None,
) -> Dict[str, Any]:
    """Parse CSV/JSON profile export, collapse duplicates by (platform, handle), and score."""
    cfg = config.normalized() if isinstance(config, DiscoveryConfig) else DiscoveryConfig.from_dict(config or {})
    detected = fmt.lower().strip()
    if detected == "auto":
        stripped = content.lstrip()
        detected = "json" if stripped.startswith(("[", "{")) else "csv"

    raw_rows = (
        _parse_json_rows(content, default_platform)
        if detected == "json"
        else _parse_csv_rows(content, default_platform)
    )

    unique_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for row in raw_rows:
        plat = str(row.get("platform") or default_platform).lower().strip()
        norm = normalize_handle(str(row.get("handle") or row.get("profile_url") or ""), plat)
        if not norm:
            continue
        key = (plat, norm)
        candidate = {
            "platform": plat,
            "handle": norm,
            "normalized_handle": norm,
            "display_name": str(row.get("display_name") or "").strip(),
            "bio": str(row.get("bio") or "").strip(),
            "followers": row.get("followers"),
            "external_url": str(row.get("external_url") or "").strip(),
            "profile_url": build_profile_url(plat, norm, str(row.get("profile_url") or "")),
        }
        if key not in unique_map:
            unique_map[key] = candidate
        else:
            existing = unique_map[key]
            # Merge richer fields from duplicate row
            if not existing["display_name"] and candidate["display_name"]:
                existing["display_name"] = candidate["display_name"]
            if len(candidate["bio"]) > len(existing["bio"]):
                existing["bio"] = candidate["bio"]
            if existing["followers"] is None and candidate["followers"] is not None:
                existing["followers"] = candidate["followers"]
            if not existing["external_url"] and candidate["external_url"]:
                existing["external_url"] = candidate["external_url"]

    scored: List[Dict[str, Any]] = []
    counts = {"approved": 0, "review": 0, "rejected": 0}
    for item in unique_map.values():
        res = score_profile(item, cfg)
        counts[res["status"]] += 1
        scored.append(res)

    scored.sort(key=lambda r: (r["score"], r.get("followers") or 0), reverse=True)

    return {
        "rows_read": len(raw_rows),
        "unique_count": len(scored),
        "duplicates_removed": max(0, len(raw_rows) - len(scored)),
        "approved_count": counts["approved"],
        "review_count": counts["review"],
        "rejected_count": counts["rejected"],
        "profiles": scored,
    }
