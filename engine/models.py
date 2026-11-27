"""Data models for runs, discovered profiles, configurations, and credential slots."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


DEFAULT_AMBIGUOUS_TOKENS = [
    "alex",
    "sam",
    "jordan",
    "taylor",
    "chris",
    "andrea",
    "studio",
    "bot",
    "fanpage",
    "news",
    "community",
]

DEFAULT_DISAMBIGUATION_SUFFIXES = [
    "a",
    "ia",
    "ina",
    "andra",
    "tina",
    "tv",
    "bot",
    "official",
]


def _clean_str_list(raw: Any) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        items = [part.strip() for part in raw.replace("\n", ",").split(",")]
        return [item for item in items if item]
    if isinstance(raw, (list, tuple, set)):
        return [str(item).strip() for item in raw if str(item).strip()]
    return []


@dataclass
class DiscoveryConfig:
    """Configuration controlling a multi-platform discovery run."""

    platform: str = "x"
    mode: str = "demo"  # "demo" | "live"
    preset_id: str = "ai-ml"
    seed_handles: List[str] = field(default_factory=list)
    search_query: str = ""
    whitelist_keywords: List[str] = field(default_factory=list)
    blacklist_keywords: List[str] = field(default_factory=list)
    target_domains: List[str] = field(default_factory=list)
    ambiguous_tokens: List[str] = field(default_factory=lambda: list(DEFAULT_AMBIGUOUS_TOKENS))
    disambiguation_suffixes: List[str] = field(
        default_factory=lambda: list(DEFAULT_DISAMBIGUATION_SUFFIXES)
    )
    min_followers: int = 10
    max_followers: int = 5000000
    approve_threshold: int = 45
    review_threshold: int = 20
    hard_reject_blacklist: bool = True
    enable_ambiguity_triage: bool = True
    workers: int = 3
    interval_min: float = 0.25
    interval_max: float = 0.65
    max_depth: int = 2
    max_profiles: int = 45
    max_following_per_node: int = 12

    def normalized(self) -> "DiscoveryConfig":
        """Clamp and normalize numeric and list parameters."""
        workers = max(1, min(8, int(self.workers)))
        i_min = max(0.05, float(self.interval_min))
        i_max = max(i_min, float(self.interval_max))
        max_depth = max(1, min(3, int(self.max_depth)))
        max_profiles = max(1, min(500, int(self.max_profiles)))
        max_following = max(1, min(50, int(self.max_following_per_node)))
        min_f = max(0, int(self.min_followers))
        max_f = max(min_f, int(self.max_followers))
        app_t = max(1, min(100, int(self.approve_threshold)))
        rev_t = max(0, min(app_t, int(self.review_threshold)))
        mode = "live" if str(self.mode).lower() == "live" else "demo"
        platform = str(self.platform).lower().strip() or "x"

        return DiscoveryConfig(
            platform=platform,
            mode=mode,
            preset_id=str(self.preset_id or "custom").strip(),
            seed_handles=_clean_str_list(self.seed_handles),
            search_query=str(self.search_query or "").strip(),
            whitelist_keywords=[k.lower() for k in _clean_str_list(self.whitelist_keywords)],
            blacklist_keywords=[k.lower() for k in _clean_str_list(self.blacklist_keywords)],
            target_domains=[d.lower() for d in _clean_str_list(self.target_domains)],
            ambiguous_tokens=[t.lower() for t in _clean_str_list(self.ambiguous_tokens)],
            disambiguation_suffixes=[
                s.lower() for s in _clean_str_list(self.disambiguation_suffixes)
            ],
            min_followers=min_f,
            max_followers=max_f,
            approve_threshold=app_t,
            review_threshold=rev_t,
            hard_reject_blacklist=bool(self.hard_reject_blacklist),
            enable_ambiguity_triage=bool(self.enable_ambiguity_triage),
            workers=workers,
            interval_min=i_min,
            interval_max=i_max,
            max_depth=max_depth,
            max_profiles=max_profiles,
            max_following_per_node=max_following,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DiscoveryConfig":
        if not isinstance(data, dict):
            return cls().normalized()
        return cls(
            platform=str(data.get("platform", "x")),
            mode=str(data.get("mode", "demo")),
            preset_id=str(data.get("preset_id", "ai-ml")),
            seed_handles=_clean_str_list(data.get("seed_handles")),
            search_query=str(data.get("search_query", "")),
            whitelist_keywords=_clean_str_list(data.get("whitelist_keywords")),
            blacklist_keywords=_clean_str_list(data.get("blacklist_keywords")),
            target_domains=_clean_str_list(data.get("target_domains")),
            ambiguous_tokens=_clean_str_list(
                data.get("ambiguous_tokens", DEFAULT_AMBIGUOUS_TOKENS)
            ),
            disambiguation_suffixes=_clean_str_list(
                data.get("disambiguation_suffixes", DEFAULT_DISAMBIGUATION_SUFFIXES)
            ),
            min_followers=int(data.get("min_followers", 10)),
            max_followers=int(data.get("max_followers", 5000000)),
            approve_threshold=int(data.get("approve_threshold", 45)),
            review_threshold=int(data.get("review_threshold", 20)),
            hard_reject_blacklist=bool(data.get("hard_reject_blacklist", True)),
            enable_ambiguity_triage=bool(data.get("enable_ambiguity_triage", True)),
            workers=int(data.get("workers", 3)),
            interval_min=float(data.get("interval_min", 0.25)),
            interval_max=float(data.get("interval_max", 0.65)),
            max_depth=int(data.get("max_depth", 2)),
            max_profiles=int(data.get("max_profiles", 45)),
            max_following_per_node=int(data.get("max_following_per_node", 12)),
        ).normalized()


@dataclass
class ProfileRecord:
    """Normalized social account profile scored against discovery criteria."""

    platform: str
    handle: str
    normalized_handle: str
    display_name: str = ""
    bio: str = ""
    followers: Optional[int] = None
    following_count: Optional[int] = None
    external_url: str = ""
    profile_url: str = ""
    depth: int = 0
    discovered_from: str = ""
    score: int = 0
    status: str = "review"  # "approved" | "review" | "rejected"
    review_override: Optional[str] = None
    matched_whitelist: List[str] = field(default_factory=list)
    matched_blacklist: List[str] = field(default_factory=list)
    matched_domains: List[str] = field(default_factory=list)
    ambiguity_flags: List[str] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CredentialSlot:
    """API credential slot metadata stored locally; secret token is never serialized in API output."""

    id: str
    platform: str
    label: str
    token: str
    extra_id: str = ""
    enabled: bool = True
    usage_count: int = 0
    cooldown_until: float = 0.0
    last_error: str = ""

    def to_masked_dict(self) -> Dict[str, Any]:
        tail = self.token[-4:] if len(self.token) >= 4 else "****"
        return {
            "id": self.id,
            "platform": self.platform,
            "label": self.label,
            "token_masked": f"****{tail}",
            "extra_id": self.extra_id,
            "enabled": self.enabled,
            "usage_count": self.usage_count,
            "cooldown_until": self.cooldown_until,
            "last_error": self.last_error,
        }
