"""Native window and lifetime of a private loopback instance. No exposed JS API."""

from __future__ import annotations

import contextlib
import errno
import json
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn

from engine import __version__
from engine.app import ASSETS, app


def data_directory() -> Path:
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "Reachly" / "Data"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Reachly"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "reachly"


class AlreadyRunning(RuntimeError):
    """The same desktop store is already in use by this OS user."""


@contextlib.contextmanager
def exclusive_store(root: Path):
    # Lock the open file, never the existence of its name. The OS releases the lock
    # when a process crashes. Keeping the inode prevents a close/unlink race.
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    marker = root / "desktop.lock"
    if marker.is_symlink():
        raise RuntimeError("Unexpected desktop lock path.")
    with marker.open("a+b") as handle:
        handle.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise
            raise AlreadyRunning from exc
        yield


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
        if result.get("discovery_results"):
            execute(
                """document.querySelector('input[aria-label="Select Park Avenue Counsel"]').click();void 0"""
            )
            while time.monotonic() < deadline:
                if execute("Boolean(document.querySelector('.list-toolbar button:not(:disabled)'))"):
                    execute("document.querySelector('.list-toolbar').requestSubmit();void 0")
                    break
                time.sleep(0.2)
            while time.monotonic() < deadline:
                trigger = "[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Run research')"
                if execute("Boolean(" + trigger + ")"):
                    execute(trigger + ".click();void 0")
                    result["saved"] = True
                    break
                time.sleep(0.2)
            while time.monotonic() < deadline:
                if execute("Boolean(document.querySelector('.source-entry'))"):
                    result["evidence"] = True
                    break
                time.sleep(0.3)
        if not result.get("evidence"):
            result["diagnostic"] = execute("document.body.innerText.slice(0,1100)")
    except Exception as exc:
        result["error"] = type(exc).__name__
    finally:
        window.destroy()


def run(root: Path, smoke=False):
    with exclusive_store(root):
        if smoke:
            try:
                with exclusive_store(root):
                    raise RuntimeError("A second desktop instance obtained the same store.")
            except AlreadyRunning:
                pass
        return serve_window(root, smoke)


def serve_window(root: Path, smoke: bool):
    import webview

    # Use a distinct, per-user store even if the shell launched a remote server earlier.
    for key in list(os.environ):
        if key.startswith("REACHLY_"):
            del os.environ[key]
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
    result = {"version": __version__, "api": True, "exclusive_store": True}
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
        return int(not result.get("evidence") or "error" in result)
    try:
        run(data_directory())
    except Exception as exc:
        message = (
            "Reachly could not open. Check your data folder and WebView runtime. "
            f"Keep your database and vault key together. Error type: {type(exc).__name__}."
        )
        if isinstance(exc, AlreadyRunning):
            message = (
                "Reachly is already running. Return to its window or wait for it to finish closing."
            )
        if sys.platform == "win32":
            import ctypes

            ctypes.windll.user32.MessageBoxW(
                None, message, "Reachly", 0x40 if isinstance(exc, AlreadyRunning) else 0x10
            )
        elif sys.platform.startswith("linux"):
            print(message, file=sys.stderr)
            with contextlib.suppress(Exception):
                import gi

                gi.require_version("Gtk", "3.0")
                from gi.repository import Gtk

                dialog = Gtk.MessageDialog(
                    message_type=Gtk.MessageType.INFO
                    if isinstance(exc, AlreadyRunning)
                    else Gtk.MessageType.ERROR,
                    buttons=Gtk.ButtonsType.CLOSE,
                    text="Reachly",
                )
                dialog.format_secondary_text(message)
                dialog.run()
                dialog.destroy()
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
