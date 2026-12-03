"""Multi-worker BFS discovery runner supporting Pause, Resume, Stop, and credential rotation."""

from __future__ import annotations

import random
import threading
import time
from typing import Any, Dict, List, Optional

from connectors import create_connector
from connectors.base import ConnectorAuthError, ConnectorError, RateLimitError
from engine.credentials import CredentialPoolManager
from engine.models import CredentialSlot, DiscoveryConfig
from engine.scoring import normalize_handle, score_profile
from storage.db import DiscoveryDatabase


class RunController:
    """Thread-safe controller owning N worker threads for a single discovery run."""

    def __init__(
        self,
        run_id: str,
        config: DiscoveryConfig,
        db: DiscoveryDatabase,
        credential_pool: CredentialPoolManager,
    ) -> None:
        self.run_id = run_id
        self.config = config.normalized()
        self.db = db
        self.pool = credential_pool
        self.connector = create_connector(self.config.platform, self.config.mode)

        self._pause_event = threading.Event()
        self._pause_event.set()  # set = unpaused
        self._stop_event = threading.Event()
        self._state_lock = threading.Lock()
        self._workers: List[threading.Thread] = []
        self._worker_status: Dict[str, Dict[str, Any]] = {}
        self._started = False

    def start(self) -> None:
        with self._state_lock:
            if self._started:
                return
            self._started = True

        self.db.reset_in_progress_frontier(self.run_id)
        if not self._prepare_initial_frontier():
            return

        self.db.update_run_status(self.run_id, "running")
        self.db.add_log(
            self.run_id,
            "INFO",
            "orchestrator",
            (
                f"Started {self.config.platform.upper()} discovery in {self.config.mode.upper()} mode "
                f"with {self.config.workers} parallel worker(s) "
                f"[interval {self.config.interval_min:.2f}s–{self.config.interval_max:.2f}s]."
            ),
        )

        for idx in range(self.config.workers):
            wid = f"worker-{idx + 1}"
            self._worker_status[wid] = {
                "worker_id": wid,
                "state": "idle",
                "current_handle": "",
                "processed_count": 0,
                "slot_label": "-",
            }
            th = threading.Thread(target=self._worker_loop, args=(wid,), daemon=True)
            self._workers.append(th)
            th.start()

        monitor = threading.Thread(target=self._monitor_completion, daemon=True)
        monitor.start()

    def _acquire_slot_if_needed(self) -> Optional[CredentialSlot]:
        if self.config.mode != "live":
            return None
        slot = self.pool.acquire_slot(self.config.platform)
        if self.connector.requires_auth and not slot:
            raise ConnectorAuthError(
                f"{self.connector.display_name} live mode requires an active credential slot in API Key Pool."
            )
        return slot

    def _prepare_initial_frontier(self) -> bool:
        """Enqueue user seeds or discover initial seeds via query before starting workers."""
        if self.db.count_pending_or_active(self.run_id) > 0:
            return True

        seeds = list(self.config.seed_handles)
        if not seeds:
            try:
                slot = self._acquire_slot_if_needed()
                seeds = self.connector.search_seeds(
                    self.config.search_query or "engineering", limit=5, slot=slot
                )
                self.db.add_log(
                    self.run_id,
                    "INFO",
                    "orchestrator",
                    f"Seed search returned {len(seeds)} account(s): {', '.join(seeds[:5])}",
                )
            except ConnectorError as exc:
                self.db.add_log(self.run_id, "ERROR", "orchestrator", str(exc))
                self.db.update_run_status(self.run_id, "error", str(exc))
                return False

        enqueued = 0
        for raw in seeds:
            norm = normalize_handle(raw, self.config.platform)
            if norm and self.db.enqueue_frontier(self.run_id, raw.lstrip("@"), norm, depth=0, discovered_from="seed"):
                enqueued += 1

        if enqueued == 0:
            msg = "No valid seed handles could be resolved for this search."
            self.db.add_log(self.run_id, "WARN", "orchestrator", msg)
            self.db.update_run_status(self.run_id, "completed")
            return False
        return True

    def pause(self) -> None:
        self._pause_event.clear()
        self.db.update_run_status(self.run_id, "paused")
        self.db.add_log(self.run_id, "INFO", "orchestrator", "Run paused by user.")

    def resume(self) -> None:
        self.db.update_run_status(self.run_id, "running")
        self.db.add_log(self.run_id, "INFO", "orchestrator", "Run resumed by user.")
        self._pause_event.set()

    def stop(self) -> None:
        self._stop_event.set()
        self._pause_event.set()
        self.db.reset_in_progress_frontier(self.run_id)
        self.db.update_run_status(self.run_id, "stopped")
        self.db.add_log(self.run_id, "WARN", "orchestrator", "Run stopped cleanly by user.")

    def _sleep_interruptible(self, seconds: float) -> bool:
        """Sleep up to `seconds`, returning False early if stopped."""
        deadline = time.time() + max(0.0, seconds)
        while time.time() < deadline:
            if self._stop_event.is_set():
                return False
            time.sleep(min(0.1, max(0.01, deadline - time.time())))
        return not self._stop_event.is_set()

    def _wait_if_paused(self, wid: str) -> bool:
        while not self._pause_event.is_set():
            if self._stop_event.is_set():
                return False
            self._set_worker(wid, state="paused", current_handle="")
            time.sleep(0.1)
        return not self._stop_event.is_set()

    def _set_worker(self, wid: str, **fields: Any) -> None:
        with self._state_lock:
            if wid in self._worker_status:
                self._worker_status[wid].update(fields)

    def _inc_worker_processed(self, wid: str) -> None:
        with self._state_lock:
            if wid in self._worker_status:
                self._worker_status[wid]["processed_count"] += 1

    def get_worker_states(self) -> List[Dict[str, Any]]:
        with self._state_lock:
            return [dict(v) for v in self._worker_status.values()]

    def _worker_loop(self, wid: str) -> None:
        while not self._stop_event.is_set():
            if not self._wait_if_paused(wid):
                break

            run = self.db.get_run(self.run_id)
            if not run or run["unique_profiles"] >= self.config.max_profiles:
                break

            item = self.db.claim_next_frontier(self.run_id)
            if not item:
                if self.db.count_pending_or_active(self.run_id) == 0:
                    break
                self._set_worker(wid, state="waiting", current_handle="")
                if not self._sleep_interruptible(0.15):
                    break
                continue

            handle = item["handle"]
            norm = item["normalized_handle"]
            depth = int(item["depth"])
            self._set_worker(wid, state="fetching", current_handle=norm)

            slot: Optional[CredentialSlot] = None
            try:
                slot = self._acquire_slot_if_needed()
                slot_label = slot.label if slot else self.config.mode
                self._set_worker(wid, slot_label=slot_label)

                raw_prof = self.connector.fetch_profile(handle, slot=slot)
                if not raw_prof:
                    self.db.complete_frontier(item["id"], "done")
                    self.db.add_log(self.run_id, "WARN", wid, f"@{norm} returned no public data; skipped.")
                    continue

                raw_prof["depth"] = depth
                raw_prof["discovered_from"] = item.get("discovered_from", "")
                scored = score_profile(raw_prof, self.config)
                scored["depth"] = depth
                scored["discovered_from"] = item.get("discovered_from", "")

                # Respect target profile cap strictly before inserting
                current_run = self.db.get_run(self.run_id)
                if current_run and current_run["unique_profiles"] >= self.config.max_profiles:
                    self.db.complete_frontier(item["id"], "pending")
                    break

                src_norm = scored["normalized_handle"] or norm
                inserted, _ = self.db.upsert_profile_if_new(self.run_id, scored)
                if inserted:
                    self._inc_worker_processed(wid)
                    self.db.add_log(
                        self.run_id,
                        "INFO",
                        wid,
                        f"Saved @{scored['normalized_handle']} [score={scored['score']}, status={scored['status']}]",
                    )

                if depth < self.config.max_depth:
                    neighbors = self.connector.fetch_following(
                        handle, limit=self.config.max_following_per_node, slot=slot
                    )
                    added_edges = 0
                    for nb in neighbors:
                        nb_norm = normalize_handle(nb, self.config.platform)
                        if not nb_norm or nb_norm == src_norm or nb_norm == norm:
                            continue
                        self.db.add_edge(self.run_id, src_norm, nb_norm)
                        added_new = self.db.enqueue_frontier(
                            self.run_id,
                            nb.lstrip("@"),
                            nb_norm,
                            depth=depth + 1,
                            discovered_from=src_norm,
                        )
                        if not added_new:
                            self.db.increment_duplicate_skipped(self.run_id, 1)
                        else:
                            added_edges += 1
                    if added_edges:
                        self.db.add_log(
                            self.run_id,
                            "DEBUG",
                            wid,
                            f"@{norm} -> queued {added_edges} new neighbor(s) at depth {depth + 1}",
                        )

                self.db.complete_frontier(item["id"], "done")

            except RateLimitError as exc:
                self._set_worker(wid, state="rate_limited")
                if slot:
                    self.pool.mark_rate_limited(slot.id, exc.retry_after)
                self.db.complete_frontier(item["id"], "pending")
                self.db.add_log(self.run_id, "WARN", wid, str(exc))
                # Pause briefly or rotate if multiple tokens exist
                wait_sec = (
                    0.5
                    if self.pool.has_available_slot(self.config.platform)
                    else min(exc.retry_after, 10.0)
                )
                if not self._sleep_interruptible(wait_sec):
                    break

            except ConnectorAuthError as exc:
                if slot:
                    self.pool.mark_error(slot.id, str(exc))
                self.db.complete_frontier(item["id"], "pending")
                self.db.add_log(self.run_id, "ERROR", wid, str(exc))
                self.db.update_run_status(self.run_id, "error", str(exc))
                self._stop_event.set()
                break

            except ConnectorError as exc:
                self.db.complete_frontier(item["id"], "done")
                self.db.add_log(self.run_id, "WARN", wid, f"@{norm}: {exc}")

            except Exception as exc:  # pragma: no cover - defensive guard
                self.db.complete_frontier(item["id"], "done")
                self.db.add_log(self.run_id, "ERROR", wid, f"Unexpected worker error on @{norm}: {exc}")

            delay = random.uniform(self.config.interval_min, self.config.interval_max)
            self._set_worker(wid, state="sleeping")
            if not self._sleep_interruptible(delay):
                break

        self._set_worker(wid, state="stopped", current_handle="")

    def _monitor_completion(self) -> None:
        for th in self._workers:
            th.join()
        run = self.db.get_run(self.run_id)
        if not run:
            return
        if not self._stop_event.is_set() and run["status"] not in ("stopped", "error"):
            self.db.recompute_run_counts(self.run_id)
            self.db.update_run_status(self.run_id, "completed")
            final_run = self.db.get_run(self.run_id) or run
            self.db.add_log(
                self.run_id,
                "INFO",
                "orchestrator",
                (
                    f"Completed run: {final_run['unique_profiles']} unique profiles "
                    f"({final_run['approved_count']} approved, {final_run['review_count']} needs review, "
                    f"{final_run['rejected_count']} rejected; {final_run['duplicates_skipped']} duplicates skipped)."
                ),
            )


class DiscoveryOrchestrator:
    """Registry managing run controllers across concurrent discovery jobs."""

    def __init__(self, db: DiscoveryDatabase, credential_pool: CredentialPoolManager) -> None:
        self.db = db
        self.pool = credential_pool
        self._lock = threading.Lock()
        self._controllers: Dict[str, RunController] = {}

    def start_run(self, run_id: str) -> Dict[str, Any]:
        run = self.db.get_run(run_id)
        if not run:
            raise ValueError(f"Run '{run_id}' not found.")
        config = DiscoveryConfig.from_dict(run["config"])
        with self._lock:
            existing = self._controllers.get(run_id)
            if existing and run["status"] == "paused":
                existing.resume()
                return self.db.get_run(run_id) or run
            ctrl = RunController(run_id, config, self.db, self.pool)
            self._controllers[run_id] = ctrl
        ctrl.start()
        return self.db.get_run(run_id) or run

    def pause_run(self, run_id: str) -> Dict[str, Any]:
        with self._lock:
            ctrl = self._controllers.get(run_id)
        if not ctrl:
            raise ValueError(f"No active controller for run '{run_id}'.")
        ctrl.pause()
        return self.db.get_run(run_id)  # type: ignore[return-value]

    def resume_run(self, run_id: str) -> Dict[str, Any]:
        with self._lock:
            ctrl = self._controllers.get(run_id)
        if not ctrl:
            return self.start_run(run_id)
        ctrl.resume()
        return self.db.get_run(run_id)  # type: ignore[return-value]

    def stop_run(self, run_id: str) -> Dict[str, Any]:
        with self._lock:
            ctrl = self._controllers.get(run_id)
        if ctrl:
            ctrl.stop()
        else:
            self.db.reset_in_progress_frontier(run_id)
            self.db.update_run_status(run_id, "stopped")
        return self.db.get_run(run_id)  # type: ignore[return-value]

    def get_workers(self, run_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            ctrl = self._controllers.get(run_id)
        return ctrl.get_worker_states() if ctrl else []

    def forget_run(self, run_id: str) -> None:
        with self._lock:
            ctrl = self._controllers.pop(run_id, None)
        if ctrl:
            ctrl.stop()

    def forget_all(self) -> None:
        with self._lock:
            ctrls = list(self._controllers.values())
            self._controllers.clear()
        for c in ctrls:
            c.stop()

    def stop_all(self) -> None:
        with self._lock:
            ctrls = list(self._controllers.values())
        for c in ctrls:
            c.stop()
