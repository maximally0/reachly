# Linux release. Keep the desktop's own GTK, GI typelibs and WebKit helper processes together.
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = Path(SPECPATH).resolve().parents[1]
# The UI export is attached during packaging so design-only rebuilds reuse this stage.
extra_data = []
for package in ("tzdata", "certifi", "disposable_email_domains"):
    extra_data += collect_data_files(package)
extra_data += collect_data_files("webview", subdir="js")

a = Analysis(
    [str(root / "desktop" / "launcher.py")],
    pathex=[str(root)],
    datas=extra_data,
    hiddenimports=[
        "webview.platforms.gtk", "dns.rdtypes.ANY.MX", "importlib.abc", "pkgutil",
        "optparse",  # gi._option loads it when GLib overrides are imported.
        *collect_submodules("uvicorn"),
        *collect_submodules("dns.rdtypes"),
    ],
    # The matching PyGObject package is installed next to the frozen modules after
    # analysis. This avoids collecting system libraries from a second GTK stack.
    excludes=[
        "gi", "psycopg", "psycopg_binary", "pytest", "PIL", "mcp", "httpx",
        "tkinter", "numpy", "matplotlib", "PyQt5", "PyQt6", "PySide2", "PySide6",
        "webview.platforms.qt", "webview.platforms.winforms", "webview.platforms.cocoa",
    ],
)
a.exclude_system_libraries()
exe = EXE(
    PYZ(a.pure), a.scripts, [], exclude_binaries=True, name="Reachly",
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False, console=True,
)
bundle = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Reachly")
