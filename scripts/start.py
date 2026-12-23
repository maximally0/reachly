"""Bootstrap the local installation. Execute with uv run --locked python scripts/start.py."""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7788, help="Loopback HTTP port")
    parser.add_argument(
        "--reuse-build", action="store_true", help="Use the current out/ after a successful build"
    )
    args = parser.parse_args()
    os.chdir(ROOT)
    if not 1 <= args.port <= 65535:
        parser.error("Choose an available TCP port.")
    origin = f"http://127.0.0.1:{args.port}"
    if os.getenv("REACHLY_ORIGIN", origin).rstrip("/") != origin:
        parser.error(
            "Local setup requires the matching 127.0.0.1 origin. See the deployment guide for HTTPS."
        )
    with socket.socket() as test:
        try:
            test.bind(("127.0.0.1", args.port))
        except OSError:
            parser.error(
                f"Port {args.port} is busy. Check for a running copy or pass --port with a different port."
            )
    os.environ["NEXT_TELEMETRY_DISABLED"] = "1"
    if not args.reuse_build:
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            parser.error("Install Node.js 22 with npm first.")
        if not (ROOT / "node_modules" / "next" / "package.json").is_file():
            subprocess.run([npm, "ci", "--ignore-scripts", "--no-fund", "--no-audit"], check=True)
        subprocess.run([npm, "run", "build"], check=True)
    for part in ["", "app", "gallery", "docs"]:
        if not (ROOT / "out" / part / "index.html").is_file():
            parser.error("The web export is missing. Run again without --reuse-build.")
    print("Open " + origin + "/app/ once the server starts. Press Ctrl+C to stop.", flush=True)
    sys.path.insert(0, str(ROOT))
    from engine.__main__ import main as start_server

    sys.argv = [sys.executable, "serve", "--port", str(args.port)]
    start_server()


if __name__ == "__main__":
    main()
