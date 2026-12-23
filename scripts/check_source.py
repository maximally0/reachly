"""Check local links, guide anchors, sample data and the intended source boundary."""

from __future__ import annotations

import json
import re
import subprocess
import tomllib
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def source_files() -> list[str]:
    if (ROOT / ".git").exists():
        return sorted(
            set(x.decode() for x in git("ls-files", "-co", "--exclude-standard", "-z").split(b"\0") if x)
        )
    folders = (
        ".cache",
        ".next",
        ".venv",
        "node_modules",
        "build",
        "release",
        "dist",
        "out",
        "test-results",
        ".pytest_cache",
        ".ruff_cache",
        "__pycache__",
    )
    files = []
    for path, dirs, names in ROOT.walk():
        dirs[:] = [d for d in dirs if d not in folders]
        files.extend(
            (path / n).relative_to(ROOT).as_posix()
            for n in names
            if not n.endswith((".tsbuildinfo", ".pyc")) and not n.startswith(".coverage")
        )
    return files


def version() -> str:
    package = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]
    python = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    engine = re.search(
        r'__version__ = "([0-9.]+)"', (ROOT / "engine/__init__.py").read_text(encoding="utf-8")
    )
    lock = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))["version"]
    if (
        not engine
        or not (python == package == lock == engine[1])
        or not re.fullmatch(r"\d+\.\d+\.\d+", package)
    ):
        raise ValueError("Inconsistent application version.")
    return package


def safe_source_name(name: str):
    p = PurePosixPath(name)
    excluded = {
        ".git",
        ".cache",
        ".venv",
        ".next",
        "node_modules",
        "build",
        "out",
        "dist",
        "release",
        "__pycache__",
        "playwright-report",
        "test-results",
    }
    if (
        p.is_absolute()
        or ".." in p.parts
        or "\\" in name
        or ":" in name
        or set(p.parts) & excluded
        or p.name.startswith((".env", ".coverage"))
        or p.suffix.lower()
        in {".key", ".pem", ".pfx", ".p12", ".sqlite", ".sqlite3", ".db", ".pyc", ".exe", ".dll", ".zip"}
    ):
        raise ValueError(f"Unexpected source file: {name}")


def check() -> None:
    files = source_files()
    names = set(files)
    missing = []
    local = 0
    for item in files:
        safe_source_name(item)
        path = ROOT / item
        if not path.is_file() or path.is_symlink():
            missing.append(item)
            continue
        if path.suffix not in (
            ".md",
            ".py",
            ".ts",
            ".tsx",
            ".yaml",
            ".yml",
            ".ps1",
            ".mjs",
            ".html",
            ".toml",
            ".json",
            ".css",
            ".csv",
        ):
            continue
        text = path.read_text(encoding="utf-8")
        if re.search(r"(?m)^-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----", text):
            raise ValueError("Private key material in " + item)
        if re.search(
            r"(?i)(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{32,}|gh[pousr]_[A-Za-z0-9]{30,}|rl_[A-Za-z0-9_-]{46,})",
            text,
        ):
            raise ValueError("Review a credential-shaped string in " + item)
        if path.suffix != ".md":
            continue
        markup = re.sub(r"```.*?```", "", text, flags=re.S)
        links = re.findall(r"\]\(([^\s)]+)\)", markup)
        links += re.findall(r'<(?:a|img)\b[^>]*\b(?:href|src)="([^"]+)"', markup)
        for link in links:
            dest = urlsplit(link)
            if dest.scheme or dest.netloc or not dest.path:
                continue
            target = (path.parent / unquote(dest.path)).resolve()
            if not target.is_relative_to(ROOT):
                missing.append(item + " -> " + link)
                continue
            key = target.relative_to(ROOT).as_posix()
            if key not in names and not any(n.startswith(key + "/") for n in files):
                missing.append(item + " -> " + link)
            local += 1
    guides = re.findall(
        r'^    id: "([\w-]+)",', (ROOT / "src/lib/guide.ts").read_text(encoding="utf-8"), re.M
    )
    if len(guides) != len(set(guides)) or len(guides) < 24:
        missing.append("guide index")
    for file in (ROOT / "src").rglob("*.ts*"):
        for topic in re.findall(r"/docs/#([a-z-]+)", file.read_text(encoding="utf-8")):
            if topic not in guides:
                missing.append(str(file.relative_to(ROOT)) + " -> " + topic)
    labels = json.loads((ROOT / ".github/labels.json").read_text(encoding="utf-8"))
    if not any(x.get("name") == "good first issue" for x in labels):
        missing.append("good first issue label")
    if missing:
        raise ValueError("Check source paths or references:\n" + "\n".join(missing[:20]))
    print(
        f"v{version()} · {len(files)} source files · {local} local references · {len(guides)} guide IDs"
    )


if __name__ == "__main__":
    check()
