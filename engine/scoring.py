"""Profile handle normalization, relevance scoring, and ambiguous-name disambiguation."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from engine.models import DiscoveryConfig


_PLATFORM_DOMAIN_HINTS = (
    "x.com",
    "twitter.com",
    "mobile.twitter.com",
    "instagram.com",
    "www.instagram.com",
    "youtube.com",
    "www.youtube.com",
    "github.com",
    "www.github.com",
    "bsky.app",
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def normalize_handle(raw: str, platform: str = "x") -> str:
    """Normalize a social URL or @handle into a canonical lowercase handle."""
    value = str(raw or "").strip()
    if not value:
        return ""

    if "://" in value or value.startswith("www."):
        candidate = value if "://" in value else f"https://{value}"
        parsed = urlparse(candidate)
        path = parsed.path.strip("/")
        if parsed.netloc.lower() in _PLATFORM_DOMAIN_HINTS or path:
            if path.startswith("profile/"):
                path = path[len("profile/") :]
            elif path.startswith(("_u/", "c/", "user/", "channel/")):
                parts = path.split("/", 1)
                path = parts[1] if len(parts) > 1 else parts[0]
            segment = path.split("/")[0] if path else ""
            if segment:
                value = segment
    else:
        value = value.split("?")[0].split("#")[0].rstrip("/")

    if "/" in value and not value.startswith("@"):
        parts = [p for p in value.split("/") if p]
        if parts:
            value = parts[-1]

    value = value.lstrip("@").strip().lower()
    # Strip trailing punctuation cleanly
    return value.rstrip(".,;:)")


def build_profile_url(platform: str, handle: str, existing: str = "") -> str:
    """Return canonical public profile URL for the given platform and handle."""
    if existing and existing.startswith(("http://", "https://")):
        return existing
    clean = normalize_handle(handle, platform)
    if not clean:
        return ""
    plat = platform.lower()
    if plat == "x":
        return f"https://x.com/{clean}"
    if plat == "youtube":
        if clean.startswith("uc") and len(clean) >= 20:
            return f"https://www.youtube.com/channel/{clean}"
        return f"https://www.youtube.com/@{clean}"
    if plat == "instagram":
        return f"https://www.instagram.com/{clean}/"
    if plat == "bluesky":
        return f"https://bsky.app/profile/{clean}"
    if plat == "github":
        return f"https://github.com/{clean}"
    return f"https://{plat}.example/{clean}"


def _contains_term(haystack_lower: str, term_lower: str) -> bool:
    if not term_lower:
        return False
    if term_lower[0].isalnum() and term_lower[-1].isalnum():
        pattern = r"(?<![a-z0-9])" + re.escape(term_lower) + r"(?![a-z0-9])"
        return bool(re.search(pattern, haystack_lower))
    return term_lower in haystack_lower


def _find_keyword_matches(haystack_lower: str, keywords: List[str]) -> List[str]:
    matches: List[str] = []
    seen = set()
    for kw in keywords:
        term = kw.strip().lower()
        if not term or term in seen:
            continue
        if _contains_term(haystack_lower, term):
            matches.append(term)
            seen.add(term)
    return matches


def _find_domain_matches(url_text: str, domains: List[str]) -> List[str]:
    lowered = str(url_text or "").lower()
    matches: List[str] = []
    seen = set()
    for dom in domains:
        clean = dom.strip().lower()
        if not clean or clean in seen:
            continue
        if clean in lowered:
            matches.append(clean)
            seen.add(clean)
    return matches


def detect_ambiguities(
    display_name: str,
    handle: str,
    ambiguous_tokens: List[str],
    suffixes: List[str],
) -> List[str]:
    """Detect exact unisex/generic tokens or base+suffix variants that warrant human review."""
    if not ambiguous_tokens:
        return []

    raw_source = f"{display_name} {handle}"
    # Also split camelCase boundaries before lowercasing
    camel_split = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw_source)
    tokens = _TOKEN_RE.findall(camel_split.lower())
    ambig_set = {t.strip().lower() for t in ambiguous_tokens if t.strip()}
    suffix_set = {s.strip().lower() for s in suffixes if s.strip()}

    flags: List[str] = []
    seen = set()
    for tok in tokens:
        if tok in ambig_set:
            label = f"ambiguous token: {tok}"
            if label not in seen:
                flags.append(label)
                seen.add(label)
            continue
        for base in ambig_set:
            if len(tok) > len(base) and tok.startswith(base):
                remainder = tok[len(base) :]
                if remainder in suffix_set:
                    label = f"suffix variant: {tok} ({base}+{remainder})"
                    if label not in seen:
                        flags.append(label)
                        seen.add(label)
                    break
    return flags


def score_profile(profile: Dict[str, Any], config: DiscoveryConfig) -> Dict[str, Any]:
    """Score a normalized profile against whitelist, blacklist, domains, followers, and ambiguities."""
    cfg = config.normalized() if isinstance(config, DiscoveryConfig) else DiscoveryConfig.from_dict(config)
    platform = str(profile.get("platform") or cfg.platform).lower()
    raw_handle = str(profile.get("handle") or profile.get("normalized_handle") or "")
    norm_handle = normalize_handle(raw_handle, platform)
    display_name = str(profile.get("display_name") or "").strip()
    bio = str(profile.get("bio") or "").strip()
    external_url = str(profile.get("external_url") or "").strip()
    followers_raw = profile.get("followers")
    try:
        followers = int(followers_raw) if followers_raw not in (None, "") else None
    except (TypeError, ValueError):
        followers = None

    haystack = " ".join([norm_handle, display_name, bio, external_url]).lower()
    url_haystack = f"{external_url} {bio}".lower()

    depth_raw = profile.get("depth")
    depth: Optional[int] = None
    if depth_raw is not None and depth_raw != "":
        if isinstance(depth_raw, (int, float)):
            depth = int(depth_raw)
        elif str(depth_raw).lstrip("-").isdigit():
            depth = int(str(depth_raw))

    matched_whitelist = _find_keyword_matches(haystack, cfg.whitelist_keywords)
    matched_blacklist = _find_keyword_matches(haystack, cfg.blacklist_keywords)
    matched_domains = _find_domain_matches(url_haystack, cfg.target_domains)
    ambiguity_flags = detect_ambiguities(
        display_name, norm_handle, cfg.ambiguous_tokens, cfg.disambiguation_suffixes
    )

    score = 0
    reasons: List[str] = []

    if matched_whitelist:
        wl_points = min(66, len(matched_whitelist) * 22)
        score += wl_points
        reasons.append(f"+{wl_points} whitelist matches ({', '.join(matched_whitelist[:4])})")

    if matched_domains:
        score += 15
        reasons.append(f"+15 target domain ({', '.join(matched_domains[:3])})")
    elif external_url.startswith(("http://", "https://")):
        score += 8
        reasons.append("+8 personal website")

    if followers is not None:
        if cfg.min_followers <= followers <= cfg.max_followers:
            score += 15
            reasons.append(f"+15 followers in range ({followers:,})")
        else:
            score -= 10
            reasons.append(
                f"-10 followers outside [{cfg.min_followers:,}..{cfg.max_followers:,}] ({followers:,})"
            )

    if depth is not None:
        if depth == 0:
            score += 20
            reasons.append("+20 explicit seed (depth 0)")
        elif depth == 1:
            score += 10
            reasons.append("+10 direct graph neighbor (depth 1)")

    if matched_blacklist:
        bl_penalty = 60 if cfg.hard_reject_blacklist else 35 * len(matched_blacklist)
        score -= bl_penalty
        reasons.append(f"-{bl_penalty} blacklist match ({', '.join(matched_blacklist[:3])})")

    score = max(0, min(100, int(score)))

    # Routing classification
    if matched_blacklist and cfg.hard_reject_blacklist:
        status = "rejected"
        reasons.append("Hard-rejected by blacklist keyword")
    elif (
        cfg.enable_ambiguity_triage
        and ambiguity_flags
        and len(matched_whitelist) < 2
        and score >= cfg.review_threshold
    ):
        status = "review"
        reasons.append(
            f"Routed to Needs Review ({'; '.join(ambiguity_flags[:2])}) with <2 confirming whitelist hits"
        )
    elif score >= cfg.approve_threshold:
        status = "approved"
        reasons.append(f"Auto-approved (score {score} >= {cfg.approve_threshold})")
    elif score >= cfg.review_threshold:
        status = "review"
        reasons.append(f"Borderline score ({score} in [{cfg.review_threshold}..{cfg.approve_threshold - 1}])")
    else:
        status = "rejected"
        reasons.append(f"Rejected (score {score} < {cfg.review_threshold})")

    return {
        "platform": platform,
        "handle": raw_handle.lstrip("@") or norm_handle,
        "normalized_handle": norm_handle,
        "display_name": display_name,
        "bio": bio,
        "followers": followers,
        "following_count": profile.get("following_count"),
        "external_url": external_url,
        "profile_url": build_profile_url(platform, norm_handle, str(profile.get("profile_url") or "")),
        "score": score,
        "status": status,
        "matched_whitelist": matched_whitelist,
        "matched_blacklist": matched_blacklist,
        "matched_domains": matched_domains,
        "ambiguity_flags": ambiguity_flags,
        "reasons": reasons,
    }
