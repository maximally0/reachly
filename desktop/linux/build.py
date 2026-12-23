"""Build and verify the Linux desktop from an existing Next production export."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache/linux"
RELEASE = ROOT / "release"
ROUTES = ("index.html", "app/index.html", "docs/index.html", "gallery/index.html", "icon.svg")


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def validate(directory: Path, version: str) -> list[Path]:
    prefix = f"Reachly-{version}-linux-"
    checksums = directory / (prefix + "SHA256SUMS.txt")
    native = directory / (prefix + "amd64.deb")
    portable = directory / (prefix + "x86_64.tar.gz")
    expected = []
    for path in (native, portable):
        with path.open("rb") as data:
            expected.append(hashlib.file_digest(data, "sha256").hexdigest() + "  " + path.name)
    require(checksums.read_text().splitlines() == expected, "Package checksum verification failed.")
    for name in ("deb", "portable"):
        report = json.loads((directory / "checks" / f"{name}.json").read_text(encoding="utf-8"))
        require(
            report["version"] == version
            and all(
                report.get(flag) is True
                for flag in ("api", "exclusive_store", "loaded", "demo", "saved", "evidence")
            )
            and report.get("discovery_results", 0) > 0,
            f"Invalid {name} smoke report.",
        )
        print(f"{name} passed with {report['discovery_results']} sample results", flush=True)
    with tarfile.open(portable, mode="r:gz") as archive:
        names = set(archive.getnames())
        require("Reachly/licenses/PyGObject.txt" in names, "The Linux notices are incomplete.")
        require(
            any(n.endswith(".orig.tar.xz") or n.endswith(".orig.tar.gz") for n in names),
            "Missing GI source.",
        )
        require("Reachly/_internal/libpython3.13.so.1.0" in names, "No Python runtime.")
        require(
            not any(n.endswith((".sqlite3", ".db", ".key", ".pem.key")) for n in names),
            "Private data in archive.",
        )
        for relative in ROUTES:
            handle = archive.extractfile("Reachly/_internal/out/" + relative)
            require(
                handle and handle.read() == (ROOT / "out" / relative).read_bytes(),
                "The UI changed during this build. Retry with a complete, stable export.",
            )
    return [native, portable, checksums]


def build():
    sys.path.insert(0, str(ROOT))
    from engine import __version__

    require(sys.version_info >= (3, 11), "Use Python 3.11+ to run the build driver.")
    require(shutil.which("docker"), "Start a local Docker engine with Linux containers and Buildx.")
    require(all((ROOT / "out" / file).is_file() for file in ROUTES), "Run npm run build first.")
    host = subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        cwd=ROOT,
        text=True,
    ).strip()
    for endpoint in (host, os.getenv("DOCKER_HOST") or host):
        require(endpoint.startswith(("unix:///", "npipe:////./pipe/")), "Use a local Docker engine.")
    context = subprocess.check_output(["docker", "context", "show"], cwd=ROOT, text=True).strip()
    builder = subprocess.check_output(["docker", "buildx", "inspect", context], cwd=ROOT, text=True)
    require(
        any(line.split() == ["Driver:", "docker"] for line in builder.splitlines()),
        "Use the local engine's built-in Docker builder.",
    )
    CACHE.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="build-", dir=CACHE) as temporary:
        folder = Path(temporary)
        command = [
            "docker",
            "buildx",
            "build",
            "--builder=" + context,
            "--platform=linux/amd64",
            "--target=artifacts",
            "--no-cache-filter=tested",
            "--progress=plain",
            "--output=type=local,dest=" + folder.relative_to(ROOT).as_posix(),
            "-f",
            "desktop/linux/Dockerfile",
            ".",
        ]
        subprocess.run(command, cwd=ROOT, check=True)
        products = validate(folder, __version__)
        reports = CACHE / "checks"
        reports.mkdir(exist_ok=True)
        for detail in ("deb.json", "portable.json", "debian-packages.txt", "dependencies.txt"):
            os.replace(folder / "checks" / detail, reports / detail)
        RELEASE.mkdir(exist_ok=True)
        for product in products:
            destination = RELEASE / product.name
            os.replace(product, destination)
            print(destination)


if __name__ == "__main__":
    try:
        build()
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Docker exited with status {exc.returncode}. No build was released.") from None
