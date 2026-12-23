"""Bootstrap the local installation. Execute with uv run --locked python scripts/start.py."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def install(npm: str):
    print("Installing the locked web packages. The first download can take a few minutes.", flush=True)
    result = subprocess.run(
        [npm, "ci", "--ignore-scripts", "--no-fund", "--no-audit"],
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    text = result.stderr.strip()
    # npm repeats the entire dependency tree for each stale upstream lint peer range.
    # Only condense these known diagnostics on success. New notices and failures
    # stay visible verbatim, including warnings from unrelated dependencies.
    warnings = [line.strip() for line in text.splitlines() if line.strip()]
    lint_only = bool(warnings) and all(line.lower().startswith("npm warn") for line in warnings)
    blocks = re.split(r"(?im)^npm warn ERESOLVE overriding peer dependency\s*$", text)
    known = (
        len(blocks) > 1
        and not blocks[0].strip()
        and all(
            re.search(r"While resolving: eslint-plugin-(?:import|jsx-a11y|react)@", part)
            and re.search(r"Found: eslint@10\.", part)
            and "peer eslint@" in part
            and not re.search(
                r"(?im)^npm warn (?!\s|While resolving:|Found:|Could not resolve dependency:|Conflicting peer dependency:|node_modules/|peer |dev |eslint-plugin-)",
                part,
            )
            for part in blocks[1:]
        )
    )
    if text and not result.returncode and lint_only and known:
        report = ROOT / ".cache" / "npm-peer-warnings.log"
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(result.stderr, encoding="utf-8")
        print(
            "npm reported compatibility warnings for ESLint 10 and the Next lint plugins. "
            "Full output is in .cache/npm-peer-warnings.log.",
            flush=True,
        )
    elif text:
        print(text, file=sys.stderr, flush=True)
    if result.returncode:
        raise SystemExit(
            "Web package installation failed. Check the npm output and your network, then retry."
        )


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
            install(npm)
        print("Building the website, workspace, guides and template gallery.", flush=True)
        if subprocess.run([npm, "run", "build"]).returncode:
            raise SystemExit("The web build failed. Check the first error above. No server was started.")
    for part in ["", "app", "gallery", "docs"]:
        if not (ROOT / "out" / part / "index.html").is_file():
            parser.error("The web export is missing. Run again without --reuse-build.")
    print("Starting Reachly on this computer. Press Ctrl+C to stop.", flush=True)
    print(
        f"Workspace  {origin}/app/\nGuides     {origin}/docs/\nTemplates  {origin}/gallery/", flush=True
    )
    sys.path.insert(0, str(ROOT))
    from engine.__main__ import main as start_server

    sys.argv = [sys.executable, "serve", "--port", str(args.port)]
    start_server()


if __name__ == "__main__":
    main()
