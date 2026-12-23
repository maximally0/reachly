"""Handle Compose file-backed secrets without passing them in Docker arguments."""

import os
import sys
from pathlib import Path
from urllib.parse import quote


def secret(path: str) -> str:
    value = Path(path).read_text(encoding="utf-8").rstrip("\r\n")
    if not value or any(mark in value for mark in ("\r", "\n", "\x00")):
        raise SystemExit("Use a nonempty, single-line secret.")
    return value


def main():
    os.umask(0o077)
    if os.getenv("REACHLY_REQUIRE_HTTPS") and not os.getenv("REACHLY_ORIGIN", "").startswith("https://"):
        raise SystemExit("Use an HTTPS origin with the HTTPS Compose overlay.")
    for name in ("REACHLY_KEY", "REACHLY_SETUP_CODE", "REACHLY_POSTGRES"):
        if file := os.environ.pop(name + "_FILE", ""):
            if os.getenv(name):
                raise SystemExit(f"Choose only one source for {name}.")
            os.environ[name] = secret(file)
    if file := os.environ.pop("REACHLY_DB_PASSWORD_FILE", ""):
        if os.getenv("REACHLY_POSTGRES"):
            raise SystemExit("Choose the bundled database or an external connection.")
        password = quote(secret(file), safe="")
        os.environ["REACHLY_POSTGRES"] = f"postgresql://reachly:{password}@postgres:5432/reachly"
    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
