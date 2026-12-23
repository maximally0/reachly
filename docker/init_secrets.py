"""Create a private directory of independent random secrets for a new installation."""

import argparse
import base64
import os
import secrets
import sys
from pathlib import Path


def create(target: Path):
    # On Windows 3.13+ handles 0700 as a restricted ACL at creation time.
    if os.name == "nt" and sys.version_info < (3, 13):
        raise SystemExit("Use Python 3.13 or newer on Windows for private directory permissions.")
    target.mkdir(mode=0o700)
    if os.name == "posix" and target.stat().st_mode & 0o077:
        raise SystemExit("Use a filesystem that supports private directories.")
    for name in ("vault.key", "setup-code", "db-password", "db-admin-password"):
        value = (
            base64.urlsafe_b64encode(secrets.token_bytes(32))
            if name == "vault.key"
            else secrets.token_urlsafe(32).encode("ascii")
        )
        file = target / name
        with file.open("xb") as out:
            out.write(value)
        if os.name == "posix":
            # Compose bind-mounts individual files to different, unprivileged UIDs.
            # The containing directory is private to the host user and is never mounted.
            file.chmod(0o444)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New directory outside the checkout and cloud sync")
    target = parser.parse_args().directory.expanduser().resolve()
    if target.is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Choose a directory outside the Reachly checkout.")
    try:
        create(target)
    except FileExistsError:
        parser.error(
            "Refusing to overwrite existing files. Restore an existing deployment's original keys."
        )
    print("Created four secrets. Protect and back them up separately from the database.")
