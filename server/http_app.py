"""Zero-dependency HTTP REST API & static file server built on Python stdlib ThreadingHTTPServer."""

from __future__ import annotations

import json
import mimetypes
import os
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from connectors import PLATFORM_CATALOG, create_connector
from connectors.base import ConnectorError
from engine.credentials import CredentialPoolManager
from engine.deduplicator import deduplicate_and_filter, export_profiles_csv
from engine.models import DiscoveryConfig
from engine.presets import list_presets
from engine.relationships import compare_relationships, parse_handle_list
from engine.runner import DiscoveryOrchestrator
from engine.scoring import build_profile_url, normalize_handle
from storage.db import DiscoveryDatabase


MAX_BODY_BYTES = 8 * 1024 * 1024

_CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; "
    "connect-src 'self' https://public.api.bsky.app https://api.github.com; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'"
)

_FALLBACK_FAVICON_SVG = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 28 28">'
    b'<rect width="28" height="28" rx="6" fill="#0a0a0c"/>'
    b'<circle cx="14" cy="14" r="10.5" stroke="#ededef" stroke-width="1.4" fill="none" stroke-dasharray="3 2"/>'
    b'<circle cx="14" cy="14" r="3" fill="#ffffff"/>'
    b'<circle cx="7" cy="8" r="2" fill="#60a5fa"/>'
    b'<circle cx="21.5" cy="9.5" r="2" fill="#22c55e"/>'
    b'<circle cx="18.5" cy="21.5" r="2" fill="#38bdf8"/>'
    b'<path d="M14 14L7 8M14 14L21.5 9.5M14 14L18.5 21.5" stroke="#ededef" stroke-width="1.2"/>'
    b'</svg>'
)


def _parse_int_param(
    raw: Any, default: int, min_val: int, max_val: int, field_name: str
) -> int:
    if raw is None or raw == "":
        return default
    try:
        val = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid integer for '{field_name}'.") from exc
    return max(min_val, min(max_val, val))


class AppContext:
    """Shared dependency container passed to HTTP request handlers."""

    def __init__(
        self,
        db: DiscoveryDatabase,
        pool: CredentialPoolManager,
        orchestrator: DiscoveryOrchestrator,
        web_dir: str,
    ) -> None:
        self.db = db
        self.pool = pool
        self.orchestrator = orchestrator
        self.web_dir = os.path.realpath(web_dir)


def _bootstrap_env_credentials(pool: CredentialPoolManager) -> None:
    """Optionally seed credential slots from environment variables when empty for that platform."""
    env_specs = [
        ("x", "Env X Bearer Token", "X_BEARER_TOKEN", ""),
        ("youtube", "Env YouTube API Key", "YOUTUBE_API_KEY", ""),
        ("instagram", "Env Instagram Token", "INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_IG_USER_ID"),
        ("github", "Env GitHub PAT", "GITHUB_TOKEN", ""),
    ]
    for platform, label, token_var, extra_var in env_specs:
        tok = os.environ.get(token_var, "").strip()
        if not tok or pool.list_masked(platform):
            continue
        extra = os.environ.get(extra_var, "").strip() if extra_var else ""
        pool.add_slot(platform, label, tok, extra)


class DiscoveryRequestHandler(BaseHTTPRequestHandler):
    """Serves dashboard static files and /api/* JSON + export endpoints."""

    server_version = "SocialGraphDiscovery/1.0"

    @property
    def ctx(self) -> AppContext:
        return self.server.app_ctx  # type: ignore[attr-defined]

    def log_message(self, format: str, *args: Any) -> None:  # pragma: no cover - quiet access logs
        return

    def _send_bytes(
        self,
        status: int,
        payload: bytes,
        content_type: str,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", _CSP_POLICY)
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, status: int, data: Any) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, raw, "application/json; charset=utf-8")

    def _send_error(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        if length > MAX_BODY_BYTES:
            raise ValueError("Request body exceeds 8 MB limit.")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    def _serve_static(self, req_path: str) -> None:
        clean_path = req_path.split("?", 1)[0].lstrip("/")
        if not clean_path or clean_path == "":
            clean_path = "index.html"
        if clean_path == "favicon.ico":
            svg_path = os.path.realpath(os.path.join(self.ctx.web_dir, "favicon.svg"))
            if os.path.isfile(svg_path):
                with open(svg_path, "rb") as fh:
                    self._send_bytes(HTTPStatus.OK, fh.read(), "image/svg+xml")
            else:
                self._send_bytes(HTTPStatus.OK, _FALLBACK_FAVICON_SVG, "image/svg+xml")
            return
        target = os.path.realpath(os.path.join(self.ctx.web_dir, clean_path))
        web_root = self.ctx.web_dir
        if target != web_root and not target.startswith(web_root + os.sep):
            self._send_error(HTTPStatus.FORBIDDEN, "Forbidden path.")
            return
        if not os.path.isfile(target):
            if clean_path == "favicon.svg":
                self._send_bytes(HTTPStatus.OK, _FALLBACK_FAVICON_SVG, "image/svg+xml")
                return
            self._send_error(HTTPStatus.NOT_FOUND, "File not found.")
            return
        ctype, _ = mimetypes.guess_type(target)
        if target.endswith(".svg"):
            ctype = "image/svg+xml"
        with open(target, "rb") as fh:
            data = fh.read()
        self._send_bytes(HTTPStatus.OK, data, ctype or "application/octet-stream")

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if not path.startswith("/api/"):
            self._serve_static(path)
            return

        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "mode": "backend", "version": "1.0.0"})
            return

        if path == "/api/meta":
            self._send_json(
                HTTPStatus.OK,
                {
                    "platforms": PLATFORM_CATALOG,
                    "presets": list_presets() + self.ctx.db.list_custom_presets(),
                },
            )
            return

        if path == "/api/presets/custom":
            self._send_json(HTTPStatus.OK, {"presets": self.ctx.db.list_custom_presets()})
            return

        if path == "/api/credentials":
            plat = qs.get("platform", [""])[0] or None
            self._send_json(HTTPStatus.OK, {"credentials": self.ctx.pool.list_masked(plat)})
            return

        if path == "/api/runs":
            self._send_json(HTTPStatus.OK, {"runs": self.ctx.db.list_runs()})
            return

        if path == "/api/runs/master":
            status_f = qs.get("status", ["approved"])[0]
            plat_f = qs.get("platform", [""])[0]
            fmt = qs.get("format", [""])[0].lower()
            master = self.ctx.db.list_master_profiles(status=status_f, platform=plat_f)
            if fmt == "json":
                payload = json.dumps(master["profiles"], ensure_ascii=False, indent=2).encode("utf-8")
                self._send_bytes(
                    HTTPStatus.OK,
                    payload,
                    "application/json; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="socialgraph_master.json"'},
                )
            elif fmt == "csv":
                csv_text = export_profiles_csv(master["profiles"])
                self._send_bytes(
                    HTTPStatus.OK,
                    csv_text.encode("utf-8"),
                    "text/csv; charset=utf-8",
                    {"Content-Disposition": 'attachment; filename="socialgraph_master.csv"'},
                )
            else:
                self._send_json(HTTPStatus.OK, master)
            return

        if path == "/api/audit/snapshots":
            self._send_json(HTTPStatus.OK, {"snapshots": self.ctx.db.list_audit_snapshots()})
            return

        m_run = re.match(r"^/api/runs/([A-Za-z0-9_-]+)$", path)
        if m_run:
            run_id = m_run.group(1)
            run = self.ctx.db.get_run(run_id)
            if not run:
                self._send_error(HTTPStatus.NOT_FOUND, "Run not found.")
                return
            self._send_json(
                HTTPStatus.OK,
                {"run": run, "workers": self.ctx.orchestrator.get_workers(run_id)},
            )
            return

        m_profiles = re.match(r"^/api/runs/([A-Za-z0-9_-]+)/profiles$", path)
        if m_profiles:
            run_id = m_profiles.group(1)
            if not self.ctx.db.get_run(run_id):
                self._send_error(HTTPStatus.NOT_FOUND, "Run not found.")
                return
            status_f = qs.get("status", [""])[0]
            search_f = qs.get("search", [""])[0]
            sort_f = qs.get("sort", ["score_desc"])[0]
            profiles = self.ctx.db.list_profiles(run_id, status=status_f, search=search_f, sort=sort_f)
            self._send_json(HTTPStatus.OK, {"profiles": profiles})
            return

        m_graph = re.match(r"^/api/runs/([A-Za-z0-9_-]+)/graph$", path)
        if m_graph:
            run_id = m_graph.group(1)
            if not self.ctx.db.get_run(run_id):
                self._send_error(HTTPStatus.NOT_FOUND, "Run not found.")
                return
            self._send_json(HTTPStatus.OK, self.ctx.db.get_graph(run_id))
            return

        m_logs = re.match(r"^/api/runs/([A-Za-z0-9_-]+)/logs$", path)
        if m_logs:
            run_id = m_logs.group(1)
            if not self.ctx.db.get_run(run_id):
                self._send_error(HTTPStatus.NOT_FOUND, "Run not found.")
                return
            try:
                limit = _parse_int_param(qs.get("limit", ["120"])[0], 120, 10, 500, "limit")
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json(HTTPStatus.OK, {"logs": self.ctx.db.get_logs(run_id, limit=limit)})
            return

        m_export = re.match(r"^/api/runs/([A-Za-z0-9_-]+)/export$", path)
        if m_export:
            run_id = m_export.group(1)
            run = self.ctx.db.get_run(run_id)
            if not run:
                self._send_error(HTTPStatus.NOT_FOUND, "Run not found.")
                return
            fmt = qs.get("format", ["csv"])[0].lower()
            status_f = qs.get("status", [""])[0]
            profiles = self.ctx.db.list_profiles(run_id, status=status_f)
            if fmt == "json":
                payload = json.dumps(profiles, ensure_ascii=False, indent=2).encode("utf-8")
                self._send_bytes(
                    HTTPStatus.OK,
                    payload,
                    "application/json; charset=utf-8",
                    {"Content-Disposition": f'attachment; filename="socialgraph_{run_id}.json"'},
                )
            else:
                csv_text = export_profiles_csv(profiles)
                self._send_bytes(
                    HTTPStatus.OK,
                    csv_text.encode("utf-8"),
                    "text/csv; charset=utf-8",
                    {"Content-Disposition": f'attachment; filename="socialgraph_{run_id}.csv"'},
                )
            return

        self._send_error(HTTPStatus.NOT_FOUND, "Endpoint not found.")

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
            return

        if path == "/api/presets/custom":
            try:
                preset = self.ctx.db.save_custom_preset(body)
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json(HTTPStatus.CREATED, {"preset": preset})
            return

        if path == "/api/credentials":
            try:
                slot = self.ctx.pool.add_slot(
                    platform=str(body.get("platform", "")),
                    label=str(body.get("label", "")),
                    token=str(body.get("token", "")),
                    extra_id=str(body.get("extra_id", "")),
                )
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            self._send_json(HTTPStatus.CREATED, {"credential": slot.to_masked_dict()})
            return

        if path == "/api/runs":
            try:
                cfg = DiscoveryConfig.from_dict(body.get("config") or body)
            except (ValueError, TypeError) as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, f"Invalid run configuration: {exc}")
                return
            run = self.ctx.db.create_run(cfg.to_dict())
            auto_start = bool(body.get("auto_start", True))
            if auto_start:
                run = self.ctx.orchestrator.start_run(run["id"])
            self._send_json(HTTPStatus.CREATED, {"run": run})
            return

        m_action = re.match(r"^/api/runs/([A-Za-z0-9_-]+)/(start|pause|resume|stop)$", path)
        if m_action:
            run_id, action = m_action.groups()
            try:
                if action == "start":
                    run = self.ctx.orchestrator.start_run(run_id)
                elif action == "pause":
                    run = self.ctx.orchestrator.pause_run(run_id)
                elif action == "resume":
                    run = self.ctx.orchestrator.resume_run(run_id)
                else:
                    run = self.ctx.orchestrator.stop_run(run_id)
            except ValueError as exc:
                self._send_error(HTTPStatus.NOT_FOUND, str(exc))
                return
            self._send_json(
                HTTPStatus.OK,
                {"run": run, "workers": self.ctx.orchestrator.get_workers(run_id)},
            )
            return

        m_bulk_review = re.match(r"^/api/runs/([A-Za-z0-9_-]+)/review/bulk$", path)
        if m_bulk_review:
            run_id = m_bulk_review.group(1)
            decision = str(body.get("decision", "")).lower().strip()
            source_status = str(body.get("source_status", "review")).lower().strip() or "review"
            min_score_raw = body.get("min_score")
            try:
                min_score = (
                    _parse_int_param(min_score_raw, 0, 0, 100, "min_score")
                    if min_score_raw not in (None, "")
                    else None
                )
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            search_q = str(body.get("search", ""))
            try:
                res = self.ctx.db.bulk_review_profiles(
                    run_id=run_id,
                    decision=decision,
                    source_status=source_status,
                    min_score=min_score,
                    search=search_q,
                )
            except ValueError as exc:
                msg = str(exc)
                code = HTTPStatus.NOT_FOUND if "not found" in msg.lower() else HTTPStatus.BAD_REQUEST
                self._send_error(code, msg)
                return
            self._send_json(HTTPStatus.OK, res)
            return

        m_rescore = re.match(r"^/api/runs/([A-Za-z0-9_-]+)/rescore$", path)
        if m_rescore:
            run_id = m_rescore.group(1)
            run = self.ctx.db.get_run(run_id)
            if not run:
                self._send_error(HTTPStatus.NOT_FOUND, "Run not found.")
                return
            try:
                cfg = DiscoveryConfig.from_dict(body.get("config") or run["config"])
            except (ValueError, TypeError) as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, f"Invalid rescore configuration: {exc}")
                return
            clear_overrides = bool(body.get("clear_overrides", False))
            res = self.ctx.db.rescore_run_profiles(run_id, cfg, clear_overrides=clear_overrides)
            self._send_json(HTTPStatus.OK, res)
            return

        m_review = re.match(r"^/api/runs/([A-Za-z0-9_-]+)/profiles/(\d+)/review$", path)
        if m_review:
            run_id, pid_raw = m_review.groups()
            pid = int(pid_raw)
            decision = str(body.get("decision", "")).lower().strip()
            try:
                updated = self.ctx.db.set_profile_review(run_id, pid, decision)
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            if not updated:
                self._send_error(HTTPStatus.NOT_FOUND, "Profile or run not found.")
                return
            add_wl = str(body.get("add_whitelist", "")).strip()
            add_bl = str(body.get("add_blacklist", "")).strip()
            if add_wl:
                self.ctx.db.append_run_keyword(run_id, "whitelist_keywords", add_wl)
                self.ctx.db.add_log(run_id, "INFO", "review", f"Added '{add_wl}' to run whitelist rules.")
            if add_bl:
                self.ctx.db.append_run_keyword(run_id, "blacklist_keywords", add_bl)
                self.ctx.db.add_log(run_id, "INFO", "review", f"Added '{add_bl}' to run blacklist rules.")
            self._send_json(
                HTTPStatus.OK,
                {"profile": updated, "run": self.ctx.db.get_run(run_id)},
            )
            return

        if path == "/api/import-dedupe":
            content = str(body.get("content", ""))
            fmt = str(body.get("format", "auto"))
            platform = str(body.get("platform", "x"))
            try:
                cfg = DiscoveryConfig.from_dict(body.get("config") or {"platform": platform})
                res = deduplicate_and_filter(content, fmt=fmt, default_platform=platform, config=cfg)
            except Exception as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, f"Failed to parse input: {exc}")
                return
            self._send_json(HTTPStatus.OK, res)
            return

        if path == "/api/audit/compare":
            platform = str(body.get("platform", "instagram")).lower().strip()
            ignore_raw = body.get("ignore_handles") or []
            if isinstance(ignore_raw, str):
                ignore_list = [s.strip() for s in ignore_raw.replace("\n", ",").split(",") if s.strip()]
            else:
                ignore_list = [str(s).strip() for s in ignore_raw if str(s).strip()]

            try:
                followers_rows = parse_handle_list(str(body.get("followers_content", "")), default_platform=platform)
                following_rows = parse_handle_list(str(body.get("following_content", "")), default_platform=platform)
                prev_rows = None
                snap_id = str(body.get("snapshot_id") or "").strip()
                prev_raw = str(body.get("previous_followers_content") or "").strip()
                if snap_id:
                    snap = self.ctx.db.get_audit_snapshot(snap_id)
                    if snap:
                        prev_rows = snap["followers"]
                elif prev_raw:
                    prev_rows = parse_handle_list(prev_raw, default_platform=platform)
                res = compare_relationships(
                    followers_rows,
                    following_rows,
                    ignore_handles=ignore_list,
                    previous_followers_rows=prev_rows,
                    platform=platform,
                )
            except Exception as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, f"Audit parse error: {exc}")
                return
            self._send_json(HTTPStatus.OK, res)
            return

        if path == "/api/audit/live":
            platform = str(body.get("platform", "bluesky")).lower().strip()
            mode = str(body.get("mode", "demo")).lower().strip()
            handle = str(body.get("handle", "")).strip()
            try:
                limit = _parse_int_param(body.get("limit", 50), 50, 5, 100, "limit")
            except ValueError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            if not handle:
                self._send_error(HTTPStatus.BAD_REQUEST, "Target handle is required.")
                return
            ignore_raw = body.get("ignore_handles") or []
            if isinstance(ignore_raw, str):
                ignore_list = [s.strip() for s in ignore_raw.replace("\n", ",").split(",") if s.strip()]
            else:
                ignore_list = [str(s).strip() for s in ignore_raw if str(s).strip()]
            try:
                conn = create_connector(platform, mode)
                slot = self.ctx.pool.acquire_slot(platform) if mode == "live" else None
                followers = conn.fetch_followers(handle, limit=limit, slot=slot)
                following = conn.fetch_following(handle, limit=limit, slot=slot)
                followers_rows = [
                    {
                        "platform": platform,
                        "handle": h,
                        "normalized_handle": normalize_handle(h, platform),
                        "profile_url": build_profile_url(platform, h),
                    }
                    for h in followers
                ]
                following_rows = [
                    {
                        "platform": platform,
                        "handle": h,
                        "normalized_handle": normalize_handle(h, platform),
                        "profile_url": build_profile_url(platform, h),
                    }
                    for h in following
                ]
                prev_rows = None
                snap_id = str(body.get("snapshot_id") or "").strip()
                if snap_id:
                    snap = self.ctx.db.get_audit_snapshot(snap_id)
                    if snap:
                        prev_rows = snap["followers"]
                res = compare_relationships(
                    followers_rows,
                    following_rows,
                    ignore_handles=ignore_list,
                    previous_followers_rows=prev_rows,
                    platform=platform,
                )
            except ConnectorError as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, str(exc))
                return
            except Exception as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, f"Live audit failed: {exc}")
                return
            self._send_json(HTTPStatus.OK, res)
            return

        if path == "/api/audit/snapshots":
            platform = str(body.get("platform", "instagram")).lower().strip()
            label = str(body.get("account_label", "manual-export")).strip()
            followers = body.get("followers") or []
            following = body.get("following") or []
            snap = self.ctx.db.save_audit_snapshot(platform, label, followers, following)
            self._send_json(HTTPStatus.CREATED, {"snapshot": snap})
            return

        self._send_error(HTTPStatus.NOT_FOUND, "Endpoint not found.")

    def do_DELETE(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        m_cred = re.match(r"^/api/credentials/([A-Za-z0-9_-]+)$", path)
        if m_cred:
            slot_id = m_cred.group(1)
            deleted = self.ctx.pool.delete_slot(slot_id)
            if not deleted:
                self._send_error(HTTPStatus.NOT_FOUND, "Credential slot not found.")
                return
            self._send_json(HTTPStatus.OK, {"deleted": slot_id})
            return
        m_snap = re.match(r"^/api/audit/snapshots/([A-Za-z0-9_-]+)$", path)
        if m_snap:
            snap_id = m_snap.group(1)
            deleted = self.ctx.db.delete_audit_snapshot(snap_id)
            if not deleted:
                self._send_error(HTTPStatus.NOT_FOUND, "Snapshot not found.")
                return
            self._send_json(HTTPStatus.OK, {"deleted": snap_id})
            return
        m_preset = re.match(r"^/api/presets/custom/([A-Za-z0-9_-]+)$", path)
        if m_preset:
            pid = m_preset.group(1)
            deleted = self.ctx.db.delete_custom_preset(pid)
            if not deleted:
                self._send_error(HTTPStatus.NOT_FOUND, "Custom preset not found.")
                return
            self._send_json(HTTPStatus.OK, {"deleted": pid})
            return
        if path == "/api/runs":
            self.ctx.orchestrator.forget_all()
            count = self.ctx.db.delete_all_runs()
            self._send_json(HTTPStatus.OK, {"deleted_count": count})
            return
        m_run = re.match(r"^/api/runs/([A-Za-z0-9_-]+)$", path)
        if m_run:
            run_id = m_run.group(1)
            self.ctx.orchestrator.forget_run(run_id)
            deleted = self.ctx.db.delete_run(run_id)
            if not deleted:
                self._send_error(HTTPStatus.NOT_FOUND, "Run not found.")
                return
            self._send_json(HTTPStatus.OK, {"deleted": run_id})
            return
        self._send_error(HTTPStatus.NOT_FOUND, "Endpoint not found.")


def create_http_server(
    host: str = "127.0.0.1",
    port: int = 8080,
    db_path: str = "data/discovery.db",
    credentials_path: str = "data/credentials.local.json",
    web_dir: Optional[str] = None,
) -> Tuple[ThreadingHTTPServer, AppContext]:
    """Construct the HTTP server and wire database, credentials pool, and orchestrator."""
    root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    resolved_web = web_dir or os.path.join(root_dir, "web")
    db = DiscoveryDatabase(db_path=db_path)
    db.recover_interrupted_runs()
    pool = CredentialPoolManager(file_path=credentials_path)
    _bootstrap_env_credentials(pool)
    orchestrator = DiscoveryOrchestrator(db=db, credential_pool=pool)
    ctx = AppContext(db=db, pool=pool, orchestrator=orchestrator, web_dir=resolved_web)
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer((host, port), DiscoveryRequestHandler)
    httpd.app_ctx = ctx  # type: ignore[attr-defined]
    return httpd, ctx
