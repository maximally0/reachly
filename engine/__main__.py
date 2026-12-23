import argparse
import os
import signal
import threading
from pathlib import Path

import uvicorn

from .auth import validate_origin
from .store import backup, initialize
from .worker import loop


def main():
    parser = argparse.ArgumentParser(description="Reachly application server")
    parser.add_argument(
        "command", choices=["serve", "worker", "migrate", "backup"], default="serve", nargs="?"
    )
    parser.add_argument("--port", type=int, default=7788)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    os.environ.setdefault("REACHLY_ORIGIN", f"http://127.0.0.1:{args.port}")
    validate_origin()
    if args.command == "serve":
        from .app import app

        uvicorn.run(
            app,
            host=args.host,
            port=args.port,
            access_log=False,
            proxy_headers=False,
            server_header=False,
        )
        return
    initialize()
    if args.command == "worker":
        stop = threading.Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        loop(stop)
    elif args.command == "backup":
        if not args.output:
            parser.error("Choose a new backup file with --output.")
        backup(args.output)
        print("Verified SQLite backup. Preserve your vault key separately.")


if __name__ == "__main__":
    main()
