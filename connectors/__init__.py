"""Multi-platform connector registry and factory."""

from __future__ import annotations

from typing import Dict, List

from connectors.base import BaseConnector
from connectors.bluesky import BlueskyConnector
from connectors.demo import DemoConnector
from connectors.github_conn import GitHubConnector
from connectors.instagram import InstagramConnector
from connectors.x_api import XApiConnector
from connectors.youtube import YouTubeConnector


PLATFORM_CATALOG: List[Dict[str, object]] = [
    {
        "id": "x",
        "name": "X / Twitter",
        "supports_live": True,
        "requires_auth_live": True,
        "supports_extra_id": False,
        "extra_id_label": "",
        "auth_hint": "Official X API v2 Bearer Token (supports rotating multiple slots on HTTP 429)",
    },
    {
        "id": "youtube",
        "name": "YouTube",
        "supports_live": True,
        "requires_auth_live": True,
        "supports_extra_id": False,
        "extra_id_label": "",
        "auth_hint": "Official YouTube Data API v3 Key (channels + featured/recommended sections)",
    },
    {
        "id": "instagram",
        "name": "Instagram",
        "supports_live": True,
        "requires_auth_live": True,
        "supports_extra_id": True,
        "extra_id_label": "IG Business User ID",
        "auth_hint": "Meta Graph API Business Discovery Token + IG Business User ID (or import official JSON exports)",
    },
    {
        "id": "bluesky",
        "name": "Bluesky",
        "supports_live": True,
        "requires_auth_live": False,
        "supports_extra_id": False,
        "extra_id_label": "",
        "auth_hint": "Public AT Protocol API — ready out of the box with zero API keys",
    },
    {
        "id": "github",
        "name": "GitHub",
        "supports_live": True,
        "requires_auth_live": False,
        "supports_extra_id": False,
        "extra_id_label": "",
        "auth_hint": "Official GitHub REST API — works free (60 req/hr) or with optional Personal Access Token",
    },
]


def create_connector(platform: str, mode: str) -> BaseConnector:
    """Instantiate either Demo simulator or official Live API connector for a platform."""
    plat = platform.lower().strip()
    if mode.lower().strip() != "live":
        return DemoConnector(plat)
    if plat == "bluesky":
        return BlueskyConnector()
    if plat == "github":
        return GitHubConnector()
    if plat == "youtube":
        return YouTubeConnector()
    if plat == "x":
        return XApiConnector()
    if plat == "instagram":
        return InstagramConnector()
    raise ValueError(f"Unsupported platform '{platform}'.")
