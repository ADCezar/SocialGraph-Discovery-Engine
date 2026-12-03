"""Thread-safe multi-account API credential pool with rate-limit cooldown rotation."""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from typing import Dict, List, Optional

from engine.models import CredentialSlot


class CredentialPoolManager:
    """Manages local per-platform API keys/tokens with round-robin and cooldown support."""

    def __init__(self, file_path: str = "data/credentials.local.json") -> None:
        self.file_path = file_path
        self._lock = threading.RLock()
        self._slots: Dict[str, CredentialSlot] = {}
        self._rr_index: Dict[str, int] = {}
        self._load()

    def _load(self) -> None:
        with self._lock:
            if not self.file_path or not os.path.exists(self.file_path):
                return
            try:
                with open(self.file_path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                for item in raw if isinstance(raw, list) else []:
                    slot = CredentialSlot(
                        id=str(item["id"]),
                        platform=str(item["platform"]).lower(),
                        label=str(item.get("label", "Default")),
                        token=str(item["token"]),
                        extra_id=str(item.get("extra_id", "")),
                        enabled=bool(item.get("enabled", True)),
                        usage_count=int(item.get("usage_count", 0)),
                        cooldown_until=float(item.get("cooldown_until", 0.0)),
                        last_error=str(item.get("last_error", "")),
                    )
                    self._slots[slot.id] = slot
            except (OSError, ValueError, KeyError):
                # Corrupt file should not crash app startup
                self._slots = {}

    def _save(self) -> None:
        if not self.file_path:
            return
        parent = os.path.dirname(self.file_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        payload = [
            {
                "id": s.id,
                "platform": s.platform,
                "label": s.label,
                "token": s.token,
                "extra_id": s.extra_id,
                "enabled": s.enabled,
                "usage_count": s.usage_count,
                "cooldown_until": s.cooldown_until,
                "last_error": s.last_error,
            }
            for s in self._slots.values()
        ]
        tmp_path = f"{self.file_path}.tmp.{os.getpid()}.{threading.get_ident()}"
        try:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2)
                fh.flush()
                os.fsync(fh.fileno())
            if os.name == "posix":
                os.chmod(tmp_path, 0o600)
            os.replace(tmp_path, self.file_path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def add_slot(
        self, platform: str, label: str, token: str, extra_id: str = ""
    ) -> CredentialSlot:
        """Add and persist a new API credential slot."""
        clean_token = str(token or "").strip()
        if not clean_token:
            raise ValueError("API token / key must not be empty.")
        clean_plat = str(platform or "").strip().lower()
        if not clean_plat:
            raise ValueError("Platform is required.")
        clean_label = str(label or f"{clean_plat}-slot").strip()[:64]
        with self._lock:
            slot = CredentialSlot(
                id=uuid.uuid4().hex[:10],
                platform=clean_plat,
                label=clean_label,
                token=clean_token,
                extra_id=str(extra_id or "").strip(),
            )
            self._slots[slot.id] = slot
            self._save()
            return slot

    def delete_slot(self, slot_id: str) -> bool:
        """Remove a credential slot by ID."""
        with self._lock:
            if slot_id in self._slots:
                del self._slots[slot_id]
                self._save()
                return True
            return False

    def list_masked(self, platform: Optional[str] = None) -> List[Dict[str, object]]:
        """Return all slots with masked tokens safe for UI/API responses."""
        with self._lock:
            target = platform.lower().strip() if platform else None
            return [
                slot.to_masked_dict()
                for slot in self._slots.values()
                if not target or slot.platform == target
            ]

    def has_available_slot(self, platform: str) -> bool:
        """Read-only check whether at least one enabled, non-cooldown slot exists for platform."""
        plat = platform.lower().strip()
        now = time.time()
        with self._lock:
            return any(
                s.platform == plat and s.enabled and s.cooldown_until <= now
                for s in self._slots.values()
            )

    def acquire_slot(self, platform: str) -> Optional[CredentialSlot]:
        """Pick the next available non-cooldown slot via round-robin."""
        plat = platform.lower().strip()
        now = time.time()
        with self._lock:
            candidates = [
                s
                for s in self._slots.values()
                if s.platform == plat and s.enabled and s.cooldown_until <= now
            ]
            if not candidates:
                return None
            idx = self._rr_index.get(plat, 0) % len(candidates)
            self._rr_index[plat] = idx + 1
            chosen = candidates[idx]
            chosen.usage_count += 1
            if chosen.usage_count % 10 == 0:
                self._save()
            return chosen

    def mark_rate_limited(self, slot_id: Optional[str], retry_after_sec: float = 60.0) -> None:
        """Put a credential slot into cooldown after HTTP 429 or quota exhaustion."""
        if not slot_id:
            return
        wait = max(1.0, float(retry_after_sec))
        with self._lock:
            slot = self._slots.get(slot_id)
            if slot:
                slot.cooldown_until = time.time() + wait
                slot.last_error = f"Rate-limited ({int(wait)}s cooldown)"
                self._save()

    def mark_error(self, slot_id: Optional[str], message: str) -> None:
        """Record latest error on a slot without deleting it."""
        if not slot_id:
            return
        with self._lock:
            slot = self._slots.get(slot_id)
            if slot:
                slot.last_error = str(message)[:180]
                self._save()
