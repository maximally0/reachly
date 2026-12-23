"""Stream SQLite backups and restore only to fresh Docker volumes.

Run as python -m docker.snapshot inside the image. See docs/architecture/deploy.md.
"""

import argparse
import os
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO

from cryptography.fernet import Fernet

from engine import store


def write_snapshot(output: BinaryIO):
    if os.getenv("REACHLY_POSTGRES") or not store.dbpath().is_file():
        raise SystemExit("Choose an initialized SQLite installation. Use pg_dump for PostgreSQL.")
    with TemporaryDirectory(dir=store.home()) as work:
        staged = Path(work) / "backup.sqlite3"
        store.backup(staged)
        with staged.open("rb") as data:
            shutil.copyfileobj(data, output)


def restore_key(source: BinaryIO):
    key = store.home() / "vault.key"
    if os.getenv("REACHLY_KEY") or key.exists() or store.dbpath().exists():
        raise SystemExit("A vault or database is already configured. Restore to a new volume.")
    raw = source.read(128).strip()
    if len(raw) != 44:
        raise SystemExit("The vault key must be a single Fernet key.")
    try:
        Fernet(raw)
    except ValueError:
        raise SystemExit("Invalid vault key.") from None
    with key.open("xb") as handle:
        handle.write(raw)


def restore_snapshot(source: BinaryIO):
    if os.getenv("REACHLY_POSTGRES"):
        raise SystemExit("Use pg_restore for PostgreSQL.")
    if not (os.getenv("REACHLY_KEY") or (store.home() / "vault.key").is_file()):
        raise SystemExit("Restore the original vault key first.")
    destination = store.dbpath()
    if any(destination.parent.glob(destination.name + "*")):
        raise SystemExit("A database or journal already exists. Restore to a new volume.")
    with TemporaryDirectory(dir=store.home()) as work:
        staged = Path(work) / "restore.sqlite3"
        with staged.open("xb") as handle:
            shutil.copyfileobj(source, handle)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            with closing(sqlite3.connect(staged.as_uri() + "?mode=ro", uri=True)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("integrity")
                if db.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("foreign keys")
                marker = db.execute("SELECT marker FROM key_check").fetchone()
                if not marker or store.open_secret(marker[0]) != "reachly":
                    raise ValueError("marker")
        except Exception:
            raise SystemExit(
                "Integrity or vault check failed. Check the backup and original key."
            ) from None
        # Same-volume hard link commits atomically and refuses replacement.
        os.link(staged, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("backup", "restore-key", "restore-sqlite"))
    args = parser.parse_args()
    os.umask(0o077)
    if args.action == "backup":
        if sys.stdout.isatty():
            parser.error("Choose a private destination for the binary snapshot.")
        write_snapshot(sys.stdout.buffer)
    elif args.action == "restore-key":
        restore_key(sys.stdin.buffer)
    else:
        restore_snapshot(sys.stdin.buffer)


if __name__ == "__main__":
    main()
