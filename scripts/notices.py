"""Collect notices from a locked local build, including development tools.

Run after npm ci and uv sync --locked --all-extras. No network or package imports.
A missing notice or unexpected package version requires review before packaging.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import sysconfig
import tomllib
from collections import defaultdict
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NODE = ROOT / "node_modules"
SUPPLEMENTS = ROOT / "scripts" / "notice-data"
OUTPUT = ROOT / "docs" / "research" / "THIRD_PARTY_NOTICES.txt"
LEGAL = re.compile(
    r"(?i)(?:.*[-.])?(?:licen[cs]e|copying|notice|copyright|ofl)(?:[-._][\w.-]+)?"
    r"|(?:third[-_ ]?party[-_ ]?notices?(?:text)?|copyrightnotice)(?:\.\w+)?"
)
WEBVIEW_HASHES = {
    "Microsoft.Web.WebView2.Core.dll": "8219a3135436c147f8eb02fb831e99596103eebc18b6d7b794ca93f4c67018a2",
    "Microsoft.Web.WebView2.WinForms.dll": "c48f8d729dc531288d2c53a6241effe7922ed1b947850b2442008a945c098c48",
    "runtimes/win-arm64/native/WebView2Loader.dll": "0937030efc718f3da77c5e0978fb5046e381d0bb7b01acaad31a535a1b588a33",
    "runtimes/win-x64/native/WebView2Loader.dll": "eb5335edeaa6f2122c044e82aab2351dc8c9b4e0fe5e578c71922fb61be285e7",
    "runtimes/win-x86/native/WebView2Loader.dll": "04814b2c59314c6452d61b821a4a3a5c5f8e8577b55b985f6a7a4b59f8907ec5",
}


def canonical(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def read(path: Path, boundary: Path) -> str:
    if not path.resolve().is_relative_to(boundary.resolve()):
        raise ValueError(f"Notice outside package boundary: {path.name}")
    raw = path.read_bytes()
    if b"\x00" in raw or len(raw) > 5_000_000:
        raise ValueError(f"Review binary or oversized file: {path.name}")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def legal_file(name: str) -> bool:
    return bool(LEGAL.fullmatch(name)) and not name.lower().endswith(
        (".py", ".pyc", ".js", ".ts", ".map", ".json", ".about")
    )


class Inventory:
    def __init__(self):
        self.texts: dict[str, set[str]] = defaultdict(set)
        self.counts: dict[str, int] = defaultdict(int)

    def add(self, component: str, label: str, text: str):
        # Normalize CRLF and trailing whitespace only. Keep embedded notices intact.
        body = "\n".join(line.rstrip() for line in text.splitlines()).strip("\n")
        if not body or re.search(r"(?i)(?:[a-z]:[\\/]users[\\/]|/home/[^ /]+/|/users/[^ /]+/)", body):
            raise ValueError(f"Empty notice or personal path in {component} ({label})")
        self.texts[body].add(f"{component}  [{label}]")

    def supplement(self, component: str, name: str):
        self.add(component, name, read(SUPPLEMENTS / name, SUPPLEMENTS))

    def render(self) -> str:
        lines = [
            "REACHLY  /  THIRD-PARTY NOTICES",
            "================================",
            "",
            "This inventory covers installed dependencies selected by uv.lock and",
            "package-lock.json on the build platform, including optional packages",
            "and development tools. The exact components of an artifact may vary.",
            "Original terms apply to each listed component. Identical texts are",
            "grouped, with the covered components listed above each notice.",
            "",
            "See docs/research/license-provenance.md for source and scope details.",
            "Regenerate with scripts/notices.py after installing the locked packages.",
            "",
        ]
        lines.extend(f"{key}    {count}" for key, count in sorted(self.counts.items()))
        lines.extend(["", "INDEX", "-----"])
        blocks = []
        index = []
        entries = sorted(self.texts.items(), key=lambda pair: (min(pair[1]).casefold(), pair[0]))
        for i, (text, refs) in enumerate(entries, 1):
            refs_sorted = sorted(refs)
            index.extend(f"{i:04d}  {ref}" for ref in refs_sorted)
            blocks.extend(["", "=" * 72, f"NOTICE {i:04d}", *refs_sorted, "-" * 72, text])
        lines.extend(sorted(index, key=lambda line: line[6:].casefold()))
        return "\n".join(lines + blocks) + "\n"


def python_notices(out: Inventory):
    base = Path(sys.base_prefix)
    version = ".".join(map(str, sys.version_info[:3]))
    py = f"CPython {version}"
    paths = [base / "LICENSE.txt", Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"]
    paths.append(
        Path("/usr/share/doc") / f"python{sys.version_info.major}.{sys.version_info.minor}" / "copyright"
    )
    notice = next((p for p in paths if p.is_file()), None)
    if notice is None:
        raise ValueError("Install the matching CPython license before building.")
    out.add(py, notice.name, read(notice, notice.parent))

    site = Path(sysconfig.get_path("purelib"))
    if not site.resolve().is_relative_to((ROOT / ".venv").resolve()):
        raise ValueError("Run with Reachly's .venv interpreter to exclude unrelated packages.")
    locked = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
    expected = {(canonical(p["name"]), p["version"]) for p in locked["package"]}
    installed = set()
    for dist in metadata.distributions(path=[str(site)]):
        name = canonical(dist.name)
        if name == "reachly":
            continue
        if (name, dist.version) not in expected:
            raise ValueError(
                f"Unpinned Python package {name} {dist.version}. Sync the locked environment."
            )
        installed.add(name)
        out.counts["Python packages"] += 1
        component = f"PyPI {name} {dist.version}"
        files = [
            f
            for f in dist.files or ()
            if legal_file(f.name)
            or (f.name.lower().startswith("authors") and "licenses" in f.parts)
            or str(f).endswith("licenses/isapi/README.txt")
        ]
        for file in files:
            out.add(component, file.as_posix(), read(Path(dist.locate_file(file)), site))
        if name == "packageurl-python" and not files:
            header = read(site / "packageurl/__init__.py", site).split("\n\n", 1)[0]
            if "Permission is hereby granted" not in header or "SOFTWARE." not in header:
                raise ValueError("Review packageurl-python's embedded MIT header")
            out.add(
                component,
                "packageurl/__init__.py",
                "\n".join(s.removeprefix("# ") for s in header.splitlines()),
            )
        elif name == "proxy-tools" and not files:
            source = read(site / "proxy_tools/__init__.py", site).replace("\r\n", "\n").encode()
            if (
                hashlib.sha256(source).hexdigest()
                != "d1539d95e1a713c068ca81d42e047b2c76568964cf277596d4e19efb22f476be"
            ):
                raise ValueError("Review the new proxy_tools source and BSD notice")
            out.supplement(component, "proxy_tools-0.1.0.txt")
        elif not files:
            raise ValueError(f"Review missing license for {component}")
        if name == "pywebview":
            for relative, expected_hash in WEBVIEW_HASHES.items():
                dll = site / "webview/lib" / relative
                if dll.is_file() and hashlib.sha256(dll.read_bytes()).hexdigest() != expected_hash:
                    raise ValueError(f"Review new WebView2 SDK terms for {dll.name}")
            if (site / "webview/lib/Microsoft.Web.WebView2.Core.dll").is_file():
                out.supplement("Microsoft.Web.WebView2 SDK 1.0.3856.49", "WebView2-1.0.3856.49.txt")
        if name == "psycopg-binary":
            out.supplement(component, "GPL-3.0.txt")
            out.supplement("PostgreSQL client library (optional)", "PostgreSQL-18.txt")
        if name == "certifi":
            out.add(
                component,
                "MPL source",
                f"Source distribution: https://pypi.org/project/certifi/{dist.version}/#files",
            )
    out.supplement("OpenSSL (native TLS libraries)", "OpenSSL.txt")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    required = set()
    for dep in project["dependencies"] + sum(project["optional-dependencies"].values(), []):
        required.add(canonical(re.split(r"[\[~>=<! ;]", dep)[0]))
    if missing := required - installed:
        raise ValueError(f"Run uv sync --locked --all-extras. Missing {sorted(missing)}")


def fallback_npm(name: str, folder: Path) -> tuple[str, str]:
    # Some code-only distributions omit the repository license from the npm tarball.
    families = {
        "@humanfs/types": "@humanfs/core/LICENSE",
        "@types/json5": "@types/node/LICENSE",
        "client-only": "react/LICENSE",
    }
    if name.startswith("@unrs/resolver-binding-"):
        families[name] = "unrs-resolver/LICENSE"
    if name in families:
        source = families[name]
        return source, read(NODE / source, NODE)
    readme = read(folder / "README.md", folder) if (folder / "README.md").is_file() else ""
    if name == "imurmurhash":
        return "README.md", readme[readme.index("License (MIT)") :]
    if name == "language-subtag-registry":
        return "README.md", next(s for s in readme.splitlines() if "CC0-1.0" in s)
    if name in {"language-tags", "natural-compare", "stable-hash"}:
        author = next(s for s in readme.splitlines() if s.startswith(("Copyright (c)", "Created by ")))
        template = read(NODE / "react/LICENSE", NODE)
        return (
            "README.md + MIT terms",
            f"{author}\n\n{template[template.index('Permission is hereby granted') :]}",
        )
    raise ValueError(f"Review missing npm notice for {name}")


def javascript_notices(out: Inventory):
    deps = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))["packages"]
    for path, info in deps.items():
        if not path:
            continue
        folder = ROOT / path
        if not folder.resolve().is_relative_to(NODE.resolve()):
            raise ValueError("Review unexpected package location in package-lock.json")
        if not folder.exists() and (info.get("optional") or info.get("os") or info.get("cpu")):
            continue
        manifest = json.loads(read(folder / "package.json", NODE))
        name = manifest["name"]
        if manifest["version"] != info["version"] or name != info.get(
            "name", path.rsplit("node_modules/", 1)[1]
        ):
            raise ValueError(f"Installed npm package differs from lock: {name}. Run npm ci.")
        component = f"npm {name} {info['version']}"
        out.counts["npm installations"] += 1
        files = [f for f in folder.iterdir() if f.is_file() and legal_file(f.name)]
        if not files:
            out.add(component, *fallback_npm(name, folder))
        if name == "next":
            compiled = folder / "dist/compiled"
            files.extend(f for f in compiled.rglob("*") if f.is_file() and legal_file(f.name))
        for file in files:
            out.add(component, file.relative_to(folder).as_posix(), read(file, folder))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail on a missing or stale notice file.")
    args = parser.parse_args()
    inventory = Inventory()
    python_notices(inventory)
    javascript_notices(inventory)
    content = inventory.render()
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != content:
            print("Third-party notices need regeneration on this platform.", file=sys.stderr)
            return 1
    else:
        OUTPUT.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"{OUTPUT.relative_to(ROOT)} includes {len(inventory.texts)} notice groups.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
