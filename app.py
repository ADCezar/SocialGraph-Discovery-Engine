"""Entry point for the SocialGraph Discovery Engine web server and orchestrator."""

from __future__ import annotations

import argparse
import os
import signal
import sys

from server.http_app import create_http_server


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="SocialGraph Discovery Engine Web Control Center")
    parser.add_argument(
        "--host",
        default=os.environ.get("SG_HOST", "127.0.0.1"),
        help="Bind host address (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("SG_PORT", "8080")),
        help="Bind port (default: 8080)",
    )
    parser.add_argument(
        "--db",
        default=os.environ.get("SG_DB_PATH", "data/discovery.db"),
        help="SQLite database file path",
    )
    parser.add_argument(
        "--credentials",
        default=os.environ.get("SG_CREDENTIALS_PATH", "data/credentials.local.json"),
        help="Local encrypted/gitignored credentials pool JSON file",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    httpd, ctx = create_http_server(
        host=args.host,
        port=args.port,
        db_path=args.db,
        credentials_path=args.credentials,
    )

    def _shutdown(sig: int, _frame: object) -> None:
        ctx.orchestrator.stop_all()
        ctx.db.close()
        httpd.server_close()
        sys.exit(0)

    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    display_host = "localhost" if args.host == "0.0.0.0" else args.host
    print(f"SocialGraph Discovery Engine running at http://{display_host}:{args.port}/")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        _shutdown(signal.SIGINT, None)


if __name__ == "__main__":
    main()
