"""CLI entrypoint for initializing DB, running tests, and serving locally."""

from __future__ import annotations

import argparse
import os
import unittest

from app.db import init_db
from app.server import run_server


def main() -> None:
    parser = argparse.ArgumentParser(description="Kindle Technical Ebook Companion Prototype CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init-db", help="Initialize SQLite+FTS5 DB and seed sample technical book")

    serve_p = sub.add_parser("serve", help="Run local prototype web UI and REST API")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8765")))
    serve_p.add_argument("--seed", action="store_true", help="Seed the sample engineering book if DB is empty")

    sub.add_parser("test", help="Run smoke and zero-spoiler boundary tests")

    args = parser.parse_args()
    if args.cmd == "init-db":
        path = init_db(seed=True)
        print(f"Initialized SQLite FTS5 database and seeded sample book at {path}")
    elif args.cmd == "serve":
        run_server(host=args.host, port=args.port, seed=args.seed)
    elif args.cmd == "test":
        suite = unittest.defaultTestLoader.discover("tests")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        raise SystemExit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
