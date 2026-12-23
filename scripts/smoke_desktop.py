"""Exercise the exact native executable or extracted Windows release archive."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(src):
    if not src.is_file():
        raise SystemExit(f"Missing {src.name}")
    (ROOT / ".cache").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="desktop-smoke-", dir=ROOT / ".cache", ignore_cleanup_errors=True
    ) as name:
        tmp = Path(name)
        exe = src
        if src.suffix.lower() == ".zip":
            with zipfile.ZipFile(src) as archive:
                for item in archive.infolist():
                    if not (tmp / item.filename).resolve().is_relative_to(tmp.resolve()):
                        raise SystemExit("Unexpected archive entry")
                if archive.testzip():
                    raise SystemExit("ZIP integrity failure")
                archive.extractall(tmp)
            exe = tmp / "Reachly" / "Reachly.exe"
            for required in ("LICENSE", "THIRD_PARTY_NOTICES.txt", "START_HERE.txt"):
                if not (exe.parent / required).is_file():
                    raise SystemExit("Missing " + required)
        if not exe.is_file():
            raise SystemExit("Could not locate the native program.")
        opts = {}
        if os.name == "nt":
            opts["creationflags"] = subprocess.CREATE_NO_WINDOW
        result = subprocess.run([str(exe), "--smoke-test"], cwd=tmp, timeout=150, **opts)
        data = json.loads((tmp / "desktop-smoke.json").read_text(encoding="utf-8"))
        sys.path.insert(0, str(ROOT))
        from engine import __version__

        if (
            result.returncode
            or data.get("version") != __version__
            or data.get("sample") != "Demo"
            or not all(
                data.get(k)
                for k in (
                    "api",
                    "exclusive_store",
                    "loaded",
                    "demo",
                    "discovery_results",
                    "saved",
                    "evidence",
                )
            )
        ):
            raise SystemExit(str(data))
        print(src.name, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path, nargs="+")
    for src in parser.parse_args().artifacts:
        verify(src.resolve())
