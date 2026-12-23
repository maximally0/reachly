"""Package on the target OS after npm run build and uv sync --extra desktop."""

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    from engine import __version__

    parser = argparse.ArgumentParser()
    parser.add_argument("--onefile", action="store_true", help="Single-file Windows/Linux build")
    args = parser.parse_args()
    os.chdir(ROOT)
    if not (ROOT / "out" / "app" / "index.html").exists():
        raise SystemExit("First run npm run build.")
    for folder in ["build", "release", "dist"]:
        Path(folder).mkdir(exist_ok=True)
    images = Path("build")
    subprocess.run(["node", "scripts/icons.mjs"], check=True)
    icon = images / "Reachly.png"
    if sys.platform in ("darwin", "win32"):
        icon = icon.with_suffix(".ico" if sys.platform == "win32" else ".icns")
        if sys.platform == "darwin":
            subprocess.run(
                ["iconutil", "-c", "icns", str(images / "Reachly.iconset"), "-o", str(icon)], check=True
            )
    name = "Reachly"
    flavor = "portable" if args.onefile else "bundle"
    dist = ROOT / "dist" / flavor
    work = ROOT / "build" / flavor
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name",
        name,
        "--noconfirm",
        "--clean",
        "--log-level",
        "WARN",
        "--onefile" if args.onefile else "--onedir",
        "--windowed",
        "--noupx",
        "--icon",
        str(icon.resolve()),
        "--paths",
        str(ROOT),
        "--distpath",
        str(dist),
        "--workpath",
        str(work),
        "--specpath",
        str(ROOT / "build"),
        "--add-data",
        str(ROOT / "out") + os.pathsep + "out",
        "--add-data",
        str(ROOT / "LICENSE") + os.pathsep + ".",
        "--add-data",
        str(ROOT / "docs/research/THIRD_PARTY_NOTICES.txt") + os.pathsep + ".",
        "--collect-data",
        "tzdata",
        "--collect-data",
        "disposable_email_domains",
        "--collect-data",
        "certifi",
        "--collect-submodules",
        "uvicorn",
        "--hidden-import",
        "dns.rdtypes.ANY.MX",
        "--collect-submodules",
        "dns.rdtypes",
    ]
    for module in [
        "psycopg",
        "psycopg_binary",
        "pytest",
        "PIL",
        "mcp",
        "httpx",
        "tkinter",
        "numpy",
        "matplotlib",
        "PyQt5",
        "PyQt6",
    ]:
        command += ["--exclude-module", module]
    if sys.platform == "win32":
        command += [
            "--hidden-import",
            "webview.platforms.winforms",
            "--hidden-import",
            "webview.platforms.edgechromium",
            "--collect-all",
            "pythonnet",
            "--collect-all",
            "clr_loader",
        ]
    if sys.platform == "darwin":
        command += [
            "--osx-bundle-identifier",
            "org.reachly.desktop",
            "--hidden-import",
            "webview.platforms.cocoa",
        ]
    if sys.platform.startswith("linux"):
        command += ["--hidden-import", "webview.platforms.gtk"]
    subprocess.run([*command, str(ROOT / "desktop" / "launcher.py")], check=True)
    label = f"Reachly-{__version__}-{platform.system().lower()}-{platform.machine().lower()}"
    if args.onefile:
        suffix = ".exe" if sys.platform == "win32" else ""
        target = ROOT / "release" / (label + "-portable" + suffix)
        shutil.copy2(dist / (name + suffix), target)
    elif sys.platform == "darwin":
        target = ROOT / "release" / (label + ".dmg")
        subprocess.run(
            [
                "hdiutil",
                "create",
                "-ov",
                "-srcfolder",
                str(dist / (name + ".app")),
                "-volname",
                "Reachly",
                str(target),
            ],
            check=True,
        )
    else:
        for path in ("LICENSE", "docs/research/THIRD_PARTY_NOTICES.txt", "desktop/START_HERE.txt"):
            shutil.copy2(ROOT / path, dist / name)
        target = shutil.make_archive(
            str(ROOT / "release" / label), "zip" if sys.platform == "win32" else "gztar", dist, name
        )
    print(target)


if __name__ == "__main__":
    main()
