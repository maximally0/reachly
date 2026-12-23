"""Native window and lifetime of a private loopback instance. No exposed JS API."""

from __future__ import annotations

import contextlib
import json
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
import webview

from engine import __version__
from engine.app import ASSETS, app


def data_directory() -> Path:
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "Reachly" / "Data"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Reachly"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "reachly"


def check_window(window, result):
    """An opt-in packaging test exercises the real loaded web application."""
    try:
        # WebKitGTK honors CSP for eval. Query the DOM directly without enabling unsafe-eval.
        execute = window.run_js if sys.platform.startswith("linux") else window.evaluate_js
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            try:
                if execute("Boolean(document.querySelector('button.welcome-choice'))"):
                    result["loaded"] = True
                    execute("document.querySelector('button.welcome-choice').click()")
                    break
            except Exception:
                pass
            time.sleep(0.3)
        while result.get("loaded") and time.monotonic() < deadline:
            if execute("Boolean(document.querySelector('.sky-banner'))"):
                result["demo"] = True
                result["sample"] = execute("document.querySelector('.demo-flag').textContent")
                execute("window.location.hash='discover';void 0")
                time.sleep(0.7)
                execute("document.querySelector('.searchbox').requestSubmit()")
                break
            time.sleep(0.3)
        while result.get("demo") and time.monotonic() < deadline:
            count = execute("document.querySelectorAll('.result-entry').length")
            if count:
                result["discovery_results"] = count
                break
            time.sleep(0.4)
        if not result.get("discovery_results"):
            result["diagnostic"] = execute("document.body.innerText.slice(0,1100)")
    except Exception as exc:
        result["error"] = type(exc).__name__
    finally:
        window.destroy()


def run(root: Path, smoke=False):
    # Use a distinct, per-user store even if the shell launched a remote server earlier.
    for key in list(os.environ):
        if key.startswith("REACHLY_"):
            del os.environ[key]
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not (ASSETS / "app" / "index.html").is_file():
        raise RuntimeError("Missing the application interface.")
    listener = socket.socket()
    try:
        listener.bind(("127.0.0.1", 0 if smoke else 7789))
    except OSError:
        listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    os.environ.update(REACHLY_DATA=str(root), REACHLY_ORIGIN=origin, REACHLY_DESKTOP="1")
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_config=None,
            access_log=False,
            proxy_headers=False,
            server_header=False,
            loop="asyncio",
            http="h11",
            ws="none",
            lifespan="on",
        )
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started or not thread.is_alive():
            break
        time.sleep(0.05)
    if not server.started:
        raise RuntimeError("Local storage or server did not initialize.")
    result = {"version": __version__, "api": True}
    webview.settings["ALLOW_DOWNLOADS"] = True
    webview.settings["ALLOW_FILE_URLS"] = False
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    window = webview.create_window(
        "Reachly",
        origin + "/app/",
        width=1340,
        height=915,
        min_size=(420, 560),
        background_color="#F7F8FA",
        text_select=True,
        hidden=smoke,
        focus=not smoke,
    )
    try:
        options = {"gui": "edgechromium"} if sys.platform == "win32" else {}
        if sys.platform.startswith("linux"):
            options = {"gui": "gtk", "icon": str(ASSETS / "icon.svg")}
        if smoke:
            webview.start(check_window, (window, result), private_mode=True, **options)
        else:
            webview.start(private_mode=True, **options)
    finally:
        server.should_exit = True
        thread.join(timeout=12)
        listener.close()
    return result


def main():
    if "--smoke-test" in sys.argv:
        report = Path.cwd() / "desktop-smoke.json"
        try:
            with tempfile.TemporaryDirectory(
                prefix="reachly-check-", ignore_cleanup_errors=True
            ) as path:
                result = run(Path(path), True)
        except Exception as exc:
            result = {"error": type(exc).__name__}
        report.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return int(not result.get("discovery_results"))
    try:
        run(data_directory())
    except Exception as exc:
        message = (
            "Reachly could not open. Check your data folder and WebView runtime. "
            f"Keep your database and vault key together. Error type: {type(exc).__name__}."
        )
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, "Reachly", 0x10)
        else:
            print(message, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    if not sys.stderr:
        sys.stderr = open(os.devnull, "w")
    if not sys.stdout:
        sys.stdout = open(os.devnull, "w")
    with contextlib.suppress(KeyboardInterrupt):
        sys.exit(main())
