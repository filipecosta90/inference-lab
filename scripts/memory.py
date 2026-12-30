"""Agent-neutral JSON CLI for the configured operational memory backend."""

import argparse
import json
import os
from pathlib import Path

from scripts.memory_backends import SQLiteBackend, from_environment
from scripts.memory_contract import MemoryError, normalize_record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    search = sub.add_parser("search")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=10)
    sub.add_parser("record").add_argument("path", type=Path)
    sub.add_parser("init-local", help="Explicitly create a local reference database")
    args = parser.parse_args()
    try:
        if args.command == "init-local":
            path = os.environ.get("LAB_MEMORY_SQLITE_PATH", "")
            if os.environ.get("LAB_MEMORY_BACKEND") != "sqlite" or not path.strip():
                raise MemoryError("init-local requires explicit sqlite backend and path")
            SQLiteBackend.initialize(path)
            print(json.dumps({"status": "initialized", "provider": "sqlite"}))
            return
        record = (normalize_record(json.loads(args.path.read_text()), os.environ.get("LAB_AGENT_ID"))
                  if args.command == "record" else None)
        backend = from_environment(os.environ)
        result = backend.search(args.query, args.limit) if args.command == "search" else backend.record(record)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (MemoryError, OSError, ValueError):
        parser.exit(1, "Memory operation failed; check backend configuration and private diagnostics. No successful search is implied.\n")


if __name__ == "__main__":
    main()
