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

from connectors import PLATFORM_CATALOG
from engine.credentials import CredentialPoolManager
from engine.deduplicator import deduplicate_and_filter, export_profiles_csv
from engine.models import DiscoveryConfig
from engine.presets import list_presets
from engine.runner import DiscoveryOrchestrator
from storage.db import DiscoveryDatabase


MAX_BODY_BYTES = 8 * 1024 * 1024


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
        target = os.path.realpath(os.path.join(self.ctx.web_dir, clean_path))
        web_root = self.ctx.web_dir
        if target != web_root and not target.startswith(web_root + os.sep):
            self._send_error(HTTPStatus.FORBIDDEN, "Forbidden path.")
            return
        if not os.path.isfile(target):
            self._send_error(HTTPStatus.NOT_FOUND, "File not found.")
            return
        ctype, _ = mimetypes.guess_type(target)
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
                {"platforms": PLATFORM_CATALOG, "presets": list_presets()},
            )
            return

        if path == "/api/credentials":
            plat = qs.get("platform", [""])[0] or None
            self._send_json(HTTPStatus.OK, {"credentials": self.ctx.pool.list_masked(plat)})
            return

        if path == "/api/runs":
            self._send_json(HTTPStatus.OK, {"runs": self.ctx.db.list_runs()})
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
            limit = min(500, max(10, int(qs.get("limit", ["120"])[0] or 120)))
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
            cfg = DiscoveryConfig.from_dict(body.get("config") or body)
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
            cfg = DiscoveryConfig.from_dict(body.get("config") or {"platform": platform})
            try:
                res = deduplicate_and_filter(content, fmt=fmt, default_platform=platform, config=cfg)
            except Exception as exc:
                self._send_error(HTTPStatus.BAD_REQUEST, f"Failed to parse input: {exc}")
                return
            self._send_json(HTTPStatus.OK, res)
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
    pool = CredentialPoolManager(file_path=credentials_path)
    _bootstrap_env_credentials(pool)
    orchestrator = DiscoveryOrchestrator(db=db, credential_pool=pool)
    ctx = AppContext(db=db, pool=pool, orchestrator=orchestrator, web_dir=resolved_web)
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer((host, port), DiscoveryRequestHandler)
    httpd.app_ctx = ctx  # type: ignore[attr-defined]
    return httpd, ctx
