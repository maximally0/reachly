"""Assemble a local preview from the current commit. No publishers or network calls."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import tarfile
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from check_source import ROOT, check, git, safe_source_name, version

OUT = ROOT / "release"
LABEL = f"Reachly-{version()}"
SOURCE_ROOT = f"reachly-{version()}/"
ROUTES = ("index.html", "app/index.html", "docs/index.html", "gallery/index.html")
BUNDLES = (
    "windows-amd64.zip",
    "windows-amd64-portable.exe",
    "linux-amd64.deb",
    "linux-x86_64.tar.gz",
    "linux-SHA256SUMS.txt",
)
EXTRAS = ("source.zip", "launch-kit.zip", "tour.mp4")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def fingerprint(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def artifact(suffix: str) -> str:
    return LABEL + "-" + suffix


def source_manifest() -> list[str]:
    entries = [n.decode() for n in git("ls-tree", "-rz", "--name-only", "HEAD").split(b"\0") if n]
    for name in entries:
        safe_source_name(name)
    return entries


def check_archive(path: Path, prefix: str, expected: list[str]):
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, f"Archive check failed: {path.name}")
        items = [i.filename for i in z.infolist() if not i.is_dir()]
        require(len(items) == len(set(items)), "Duplicate ZIP paths")
        require(
            set(items) == {prefix + n for n in expected}, "Archive contents differ from source manifest"
        )


def check_binaries():
    for suffix in BUNDLES:
        path = OUT / artifact(suffix)
        require(path.is_file() and not path.is_symlink(), "Missing local build: " + path.name)
    linux = (OUT / artifact("linux-SHA256SUMS.txt")).read_text(encoding="ascii")
    for suffix in ("linux-amd64.deb", "linux-x86_64.tar.gz"):
        name = artifact(suffix)
        require(fingerprint(OUT / name) + "  " + name in linux, "Linux checksum mismatch for " + name)
    with (OUT / artifact("windows-amd64-portable.exe")).open("rb") as executable:
        require(executable.read(2) == b"MZ", "Unexpected Windows binary format")
    with (OUT / artifact("linux-amd64.deb")).open("rb") as deb:
        require(deb.read(8) == b"!<arch>\n", "Unexpected Debian package format")
    bundled = {
        "Reachly/THIRD_PARTY_NOTICES.txt": ROOT / "docs/research/THIRD_PARTY_NOTICES.txt",
        "Reachly/LICENSE": ROOT / "LICENSE",
        **{"Reachly/_internal/out/" + route: ROOT / "out" / route for route in ROUTES},
    }
    with zipfile.ZipFile(OUT / artifact("windows-amd64.zip")) as z:
        require(z.testzip() is None, "Windows ZIP CRC mismatch")
        require("Reachly/Reachly.exe" in z.namelist(), "Missing Windows program")
        for member, file in bundled.items():
            require(z.read(member) == file.read_bytes(), "Stale Windows copy of " + member)
    with tarfile.open(OUT / artifact("linux-x86_64.tar.gz"), "r:gz") as tar:
        for member in tar:
            name = PurePosixPath(member.name)
            require(
                not name.is_absolute()
                and ".." not in name.parts
                and not member.issym()
                and not member.islnk(),
                "Unsafe tar member",
            )
        require(tar.getmember("Reachly/Reachly").mode & 0o111, "Linux program is not executable")
        for member, file in bundled.items():
            source = tar.extractfile(member)
            actual = source.read() if source else b""
            if member == "Reachly/THIRD_PARTY_NOTICES.txt":
                # The Debian builder adds its interpreter and GTK notices.
                require(
                    actual.startswith(b"Reachly Linux supplement")
                    and actual.endswith(file.read_bytes()),
                    "Missing Linux supplement or source notices",
                )
                require(tar.getmember("Reachly/licenses/CPython.txt").size > 0, "Missing Python license")
            else:
                require(actual == file.read_bytes(), "Stale Linux copy of " + member)
    print("Desktop archive contents match the application export, license and notices.")


def start_page():
    template = (ROOT / "scripts/start-here.html").read_text(encoding="utf-8")

    def data(file: str, kind: str):
        encoded = base64.b64encode((ROOT / file).read_bytes()).decode("ascii")
        return f"data:image/{kind};base64," + encoded

    return (
        template.replace("@@VERSION@@", version())
        .replace("@@SKY@@", data("public/images/sky-hero.jpg", "jpeg"))
        .replace("@@SCREEN@@", data("public/screens/overview.webp", "webp"))
    )


def safe_directory():
    OUT.mkdir(exist_ok=True)
    require(
        OUT.resolve() == ROOT.resolve() / "release", "Release directory must be local to the checkout"
    )


def create(source_only=False):
    safe_directory()
    check()
    require(
        not git("status", "--porcelain", "--untracked-files=normal"),
        "Commit or set aside pending source changes before assembling the release.",
    )
    entries = source_manifest()
    if not source_only:
        check_binaries()
    with tempfile.TemporaryDirectory(prefix="release-", dir=OUT) as tmp:
        folder = Path(tmp)
        archive = folder / artifact("source.zip")
        git("archive", "--format=zip", "--prefix=" + SOURCE_ROOT, "--output=" + str(archive), "HEAD")
        check_archive(archive, SOURCE_ROOT, entries)
        if source_only:
            os.replace(archive, OUT / archive.name)
            print(OUT / archive.name)
            return
        kit = folder / artifact("launch-kit.zip")
        media = [n for n in entries if n.startswith(("docs/launch/", "public/screens/"))]
        require(len(media) >= 24 and "docs/launch/reachly-tour.mp4" in media, "Missing launch assets")
        git(
            "archive",
            "--format=zip",
            "--prefix=reachly-launch/",
            "--output=" + str(kit),
            "HEAD",
            "--",
            "docs/launch",
            "public/screens",
        )
        check_archive(kit, "reachly-launch/", media)
        shutil.copyfile(ROOT / "docs/launch/reachly-tour.mp4", folder / artifact("tour.mp4"))
        (folder / "START-HERE.html").write_text(start_page(), encoding="utf-8", newline="\n")
        paths = sorted(
            [OUT / artifact(n) for n in BUNDLES] + list(folder.iterdir()), key=lambda f: f.name
        )
        details = {
            "version": version(),
            "commit": git("rev-parse", "HEAD").decode().strip(),
            "channel": "unsigned local preview",
            "files": [
                {"file": p.name, "bytes": p.stat().st_size, "sha256": fingerprint(p)} for p in paths
            ],
        }
        manifest = folder / "manifest.json"
        manifest.write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8", newline="\n")
        sums = "".join(fingerprint(path) + "  " + path.name + "\n" for path in [*paths, manifest])
        (folder / "SHA256SUMS.txt").write_text(sums, encoding="ascii", newline="\n")
        for file in folder.iterdir():
            os.replace(file, OUT / file.name)
    verify()


def verify():
    metadata = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    require(metadata["version"] == version(), "Unexpected manifest version")
    require(
        metadata["commit"] == git("rev-parse", "HEAD").decode().strip(),
        "Manifest belongs to a different commit",
    )
    names = {artifact(item) for item in (*BUNDLES, *EXTRAS)} | {"START-HERE.html"}
    require({d["file"] for d in metadata["files"]} == names, "Incomplete manifest")
    for detail in metadata["files"]:
        path = OUT / detail["file"]
        require(
            path.stat().st_size == detail["bytes"] and fingerprint(path) == detail["sha256"],
            "Manifest mismatch for " + path.name,
        )
    checksums = (OUT / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
    compared = set()
    for line in checksums:
        sha, name = line.split("  ", 1)
        require(name in names | {"manifest.json"} and name not in compared, "Unexpected SHA-256 entry")
        require(fingerprint(OUT / name) == sha, "Checksum mismatch for " + name)
        compared.add(name)
    require(names | {"manifest.json"} == compared, "Incomplete checksum file")
    for target in re.findall(r'href="([^"]+)"', (OUT / "START-HERE.html").read_text(encoding="utf-8")):
        if not target.startswith(("http://127.0.0.1:7788/", "data:")):
            require(target in compared | {"SHA256SUMS.txt"}, "Broken handoff link: " + target)
    check_archive(OUT / artifact("source.zip"), SOURCE_ROOT, source_manifest())
    print(f"Verified {len(compared)} files and the source ZIP against {metadata['commit'][:12]}.")
    print(OUT / "START-HERE.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--verify", action="store_true", help="Check the manifest and checksums")
    commands.add_argument("--source", action="store_true", help="Build just the source ZIP")
    commands.add_argument(
        "--check-binaries", action="store_true", help="Check unsigned artifacts and exported assets"
    )
    commands.add_argument(
        "--preview-page",
        action="store_true",
        help="Render the offline start page into the ignored preview directory",
    )
    args = parser.parse_args()
    if args.verify:
        verify()
    elif args.check_binaries:
        check_binaries()
    elif args.preview_page:
        folder = ROOT / ".cache" / "preview"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "START-HERE.html").write_text(start_page(), encoding="utf-8", newline="\n")
    else:
        create(args.source)
