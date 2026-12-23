"""Create a private backup or recover into a fresh project. Uses the active Compose files."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ("run", "--rm", "--no-deps", "-T", "api", "python", "-m")
PG = ("exec", "-T", "postgres")


def digest(path: Path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


class Backup:
    def __init__(self, folder: Path, vault: Path | None, *, env=None):
        self.env = os.environ if env is None else env
        self.config = json.loads(self.compose("config", "--format", "json"))
        services = self.config["services"]
        api = services["api"]["environment"]
        self.postgres = "postgres" in services
        require(
            bool(api.get("REACHLY_DB_PASSWORD_FILE")) == self.postgres
            and not api.get("REACHLY_POSTGRES")
            and not api.get("REACHLY_POSTGRES_FILE"),
            "Use the database operator's backup process for external PostgreSQL.",
        )
        self.folder = folder
        self.vault = vault
        self.data = folder / ("reachly.dump" if self.postgres else "reachly.sqlite3")
        self.manifest = folder / "manifest.json"
        if api.get("REACHLY_KEY_FILE"):
            require(vault is None, "Back up the external secrets directory separately. Omit --vault.")
            self.key = Path(self.config["secrets"]["vault-key"]["file"])
        else:
            require(
                vault is not None, "Supply --vault with a second private directory for the vault key."
            )
            require(
                not (vault.is_relative_to(folder) or folder.is_relative_to(vault)),
                "Keep the vault and data separate.",
            )
            self.key = vault / "vault.key"

    def compose(self, *args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE):
        return subprocess.run(
            ["docker", "compose", *args],
            cwd=ROOT,
            env=self.env,
            stdin=stdin,
            stdout=stdout,
            check=True,
        ).stdout

    def describe(self):
        return {"file": self.data.name, "sha256": digest(self.data), "vault_sha256": digest(self.key)}

    def create(self):
        self.folder.mkdir(mode=0o700)
        if self.vault:
            self.vault.mkdir(mode=0o700)
            with self.key.open("xb") as output:
                self.compose("exec", "-T", "api", "cat", "/var/lib/reachly/vault.key", stdout=output)
        require(self.key.is_file() and self.key.stat().st_size >= 44, "Preserve the original vault key.")
        with self.data.open("xb") as output:
            if self.postgres:
                self.compose(
                    *PG,
                    "pg_dump",
                    "-Fc",
                    "--no-owner",
                    "--no-acl",
                    "--no-comments",
                    "-U",
                    "postgres",
                    "-d",
                    "reachly",
                    stdout=output,
                )
            else:
                self.compose(
                    "exec",
                    "-T",
                    "api",
                    "python",
                    "docker/entry.py",
                    "python",
                    "-m",
                    "docker.snapshot",
                    "backup",
                    stdout=output,
                )
        require(self.data.stat().st_size, "Empty snapshot.")
        if self.postgres:
            with self.data.open("rb") as stream:
                self.compose(*PG, "pg_restore", "--list", stdin=stream, stdout=subprocess.DEVNULL)
        with self.manifest.open("x", encoding="utf-8") as out:
            json.dump(self.describe(), out, indent=2)

    def restore(self):
        try:
            check = json.loads(self.manifest.read_text(encoding="utf-8"))
        except ValueError:
            raise SystemExit("Invalid backup manifest. Use an intact backup.") from None
        require(isinstance(check, dict) and check.get("file"), "Incomplete backup manifest.")
        require(check["file"] == self.data.name, "Use the original database backend.")
        require(check == self.describe(), "The data or vault key does not match this backup.")
        # No overwrite path. A failed partial recovery also requires a fresh name.
        project = self.config["name"]
        volumes = self.config["volumes"].values()
        existing = (
            subprocess.check_output(
                ["docker", "volume", "ls", "--format", "{{.Name}}"],
                env=self.env,
                cwd=ROOT,
            )
            .decode()
            .splitlines()
        )
        require(
            not self.compose("ps", "--all", "--quiet").strip()
            and all(
                not v.get("external")
                and v["name"].startswith(project + "_")
                and v["name"] not in existing
                for v in volumes
            ),
            "Choose a fresh COMPOSE_PROJECT_NAME with no containers or data volumes.",
        )
        self.compose("build", "api")
        if self.postgres:
            self.compose("up", "--wait", "postgres")
        if self.vault:
            with self.key.open("rb") as stream:
                self.compose(*RUN, "docker.snapshot", "restore-key", stdin=stream)
        with self.data.open("rb") as stream:
            if self.postgres:
                self.compose(
                    *PG,
                    "pg_restore",
                    "--single-transaction",
                    "--no-owner",
                    "--no-acl",
                    "--role=reachly",
                    "-U",
                    "postgres",
                    "-d",
                    "reachly",
                    stdin=stream,
                )
            else:
                self.compose(*RUN, "docker.snapshot", "restore-sqlite", stdin=stream)
        self.compose(*RUN, "engine", "migrate")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "restore"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--vault", type=Path, help="Separate directory for the local vault key")
    args = parser.parse_args()
    if sys.version_info < ((3, 13) if os.name == "nt" else (3, 11)):
        parser.error("Use Python 3.13+ on Windows or 3.11+ elsewhere for private directory handling.")
    os.umask(0o077)
    folder = args.directory.expanduser().resolve()
    vault = args.vault.expanduser().resolve() if args.vault else None
    for target in (folder, vault):
        if target and target.is_relative_to(ROOT):
            parser.error("Choose a private destination outside the checkout and cloud sync.")
    try:
        copy = Backup(folder, vault)
        if args.action == "create":
            copy.create()
            print(
                "Backup complete. Store the vault separately and test a recovery before relying on it."
            )
        else:
            copy.restore()
            print(
                "Recovery complete. The API and worker remain stopped. Review restored jobs before enabling the worker."
            )
    except FileExistsError:
        parser.error("Choose new backup and vault directories. Existing files have been left in place.")
    except FileNotFoundError:
        parser.error("Check Docker, the backup, original key and parent directories.")
    except subprocess.CalledProcessError:
        parser.error(
            "Docker reported a failure. Treat incomplete output as unusable and choose a fresh destination."
        )


if __name__ == "__main__":
    main()
