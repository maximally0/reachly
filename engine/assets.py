"""Use the bundled export as the trust boundary for inline script hashes."""

from __future__ import annotations

import base64
import hashlib
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "out"


class InlineScripts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.active = False
        self.allow: set[str] = set()

    def handle_starttag(self, tag, attrs):
        self.active = tag == "script" and "src" not in dict(attrs)

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False

    def handle_data(self, data):
        if self.active and data.strip():
            fingerprint = hashlib.sha256(data.encode("utf-8")).digest()
            self.allow.add("'sha256-" + base64.b64encode(fingerprint).decode("ascii") + "'")


def policy(root: Path) -> str:
    # Only the four trusted, static build outputs can grant an inline script hash.
    scripts = InlineScripts()
    for route in ["", "app", "docs", "gallery", "_not-found"]:
        path = root / route / "index.html"
        if path.is_file():
            scripts.feed(path.read_text(encoding="utf-8"))
    scripts.close()
    sources = " ".join(sorted(scripts.allow))
    return (
        "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; "
        "form-action 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
        f"script-src 'self' {sources}; script-src-attr 'none'; connect-src 'self'; font-src 'self' data:"
    )


STATIC_CSP = policy(ROOT)
