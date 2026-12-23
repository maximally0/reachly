"""Dedicated browser-test installation. Use a fresh database on every launch."""

import os
import sys
import tempfile
from pathlib import Path

import uvicorn

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    if not (root / "out" / "app" / "index.html").is_file():
        raise SystemExit("Run npm run build before browser tests.")
    (root / ".cache").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        dir=root / ".cache", prefix="browser-", ignore_cleanup_errors=True
    ) as path:
        for name in list(os.environ):
            if name.startswith("REACHLY_"):
                del os.environ[name]
        port = int(sys.argv[1]) if len(sys.argv) > 1 else 7797
        os.environ.update(REACHLY_DATA=path, REACHLY_ORIGIN=f"http://127.0.0.1:{port}")
        from engine.app import app

        uvicorn.run(
            app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False, server_header=False
        )
