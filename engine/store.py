"""Small relational core and tenant-scoped document collections.

One SQL transaction is the unit of change. Only make external requests outside
transactions. Writes use SQLite BEGIN IMMEDIATE or a Postgres transaction lock,
so job reservations and review checks are atomic across worker processes.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from cryptography.fernet import Fernet

MIGRATIONS = [
    """
    CREATE TABLE workspaces (
      id TEXT PRIMARY KEY, slug TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
      demo INTEGER NOT NULL, settings TEXT NOT NULL, created BIGINT NOT NULL);
    CREATE TABLE access_keys (
      digest TEXT PRIMARY KEY, wid TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
      scope TEXT NOT NULL, label TEXT NOT NULL, expires BIGINT NOT NULL, created BIGINT NOT NULL);
    CREATE INDEX keys_workspace ON access_keys(wid, expires);
    CREATE TABLE records (
      wid TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
      kind TEXT NOT NULL, id TEXT NOT NULL, identity TEXT,
      data TEXT NOT NULL, created BIGINT NOT NULL, updated BIGINT NOT NULL,
      PRIMARY KEY (wid,kind,id), UNIQUE(wid,kind,identity));
    CREATE INDEX recent ON records(wid,kind,updated);
    CREATE TABLE jobs (
      id TEXT PRIMARY KEY, wid TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
      action TEXT NOT NULL, payload TEXT NOT NULL, dedup TEXT, status TEXT NOT NULL,
      attempts INTEGER NOT NULL, due BIGINT NOT NULL, lease BIGINT NOT NULL,
      progress INTEGER NOT NULL, result TEXT NOT NULL, error TEXT NOT NULL,
      created BIGINT NOT NULL, updated BIGINT NOT NULL, UNIQUE(wid,dedup));
    CREATE INDEX due_jobs ON jobs(status,due);
    CREATE INDEX job_history ON jobs(wid,created);
    """,
    """
    CREATE TABLE optouts (
      digest TEXT PRIMARY KEY, wid TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE, email TEXT NOT NULL);
    CREATE TABLE oauth (
      digest TEXT PRIMARY KEY, wid TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
      session_hash TEXT NOT NULL, payload TEXT NOT NULL, expires BIGINT NOT NULL);
    CREATE TABLE guard (bucket TEXT PRIMARY KEY, hits INTEGER NOT NULL, expires BIGINT NOT NULL);
    """,
]


class Problem(Exception):
    def __init__(self, message: str, status: int = 400):
        self.message = message
        self.status = status
        super().__init__(message)


def require(ok, message: str, status: int = 400):
    if not ok:
        raise Problem(message, status)


def now() -> int:
    return int(time.time())


def uid() -> str:
    return secrets.token_hex(12)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def home() -> Path:
    return Path(os.environ.get("REACHLY_DATA", Path.home() / ".reachly")).resolve()


def dbpath() -> Path:
    return home() / "reachly.sqlite3"


def public_origin() -> str:
    return os.environ.get("REACHLY_ORIGIN", "http://127.0.0.1:7788").rstrip("/")


def remote() -> bool:
    return public_origin().startswith("https://")


def key(*, create: bool = False) -> bytes:
    if supplied := os.environ.get("REACHLY_KEY"):
        return supplied.encode()
    file = home() / "vault.key"
    if create and not file.exists():
        try:
            fd = os.open(file, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
            with os.fdopen(fd, "wb") as out:
                out.write(Fernet.generate_key())
        except FileExistsError:
            pass
    return file.read_bytes().strip()


def seal(value) -> str:
    return Fernet(key()).encrypt(dump(value).encode()).decode()


def open_secret(value: str):
    return json.loads(Fernet(key()).decrypt(value))


class Connection:
    def __init__(self, raw, postgres):
        self.raw, self.postgres = raw, postgres

    def execute(self, sql: str, args=()):
        return self.raw.execute(sql.replace("?", "%s") if self.postgres else sql, args)

    def one(self, sql: str, args=()) -> dict | None:
        row = self.execute(sql, args).fetchone()
        return dict(row) if row is not None else None

    def rows(self, sql: str, args=()):
        return [dict(row) for row in self.execute(sql, args)]


@contextmanager
def transaction(write: bool = True):
    dsn = os.environ.get("REACHLY_POSTGRES")
    if dsn:
        import psycopg
        from psycopg.rows import dict_row

        raw = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=8)
    else:
        raw = sqlite3.connect(dbpath(), timeout=15, isolation_level=None)
        raw.row_factory = sqlite3.Row
        raw.execute("PRAGMA foreign_keys=ON")
        raw.execute("PRAGMA secure_delete=ON")
    try:
        if dsn:
            if write:
                raw.execute("SELECT pg_advisory_xact_lock(1778291457)")
            else:
                raw.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        else:
            raw.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield Connection(raw, bool(dsn))
        raw.commit()
    except BaseException:
        raw.rollback()
        raise
    finally:
        raw.close()


def initialize():
    home().mkdir(parents=True, exist_ok=True, mode=0o700)
    with transaction() as con:
        con.execute("CREATE TABLE IF NOT EXISTS versions (version INTEGER PRIMARY KEY)")
        versions = [r["version"] for r in con.rows("SELECT version FROM versions ORDER BY version")]
        current = versions[-1] if versions else 0
        require(current <= len(MIGRATIONS), "This database needs a newer Reachly version.")
        require(
            versions == list(range(1, current + 1)),
            "Incomplete migration history. Restore a verified backup.",
        )
        for index, migration in enumerate(MIGRATIONS[current:], current + 1):
            for stmt in migration.split(";"):
                if stmt.strip():
                    con.execute(stmt)
            con.execute("INSERT INTO versions VALUES (?)", (index,))
        con.execute("CREATE TABLE IF NOT EXISTS key_check (marker TEXT PRIMARY KEY)")
        saved = con.one("SELECT marker FROM key_check")
        try:
            if saved:
                require(open_secret(saved["marker"]) == "reachly", "Vault mismatch")
            else:
                # A pre-marker database may already have encrypted credentials.
                # Verify them before creating a marker. Only a fresh installation
                # may generate a key, never a read of an existing vault.
                legacy = con.one("SELECT data FROM records WHERE kind='credential' LIMIT 1")
                if legacy:
                    open_secret(json.loads(legacy["data"])["cipher"])
                else:
                    key(create=True)
                con.execute("INSERT INTO key_check VALUES (?)", (seal("reachly"),))
        except Exception:
            raise RuntimeError("Restore the original vault key before starting Reachly.") from None


def backup(destination: Path):
    require(not os.environ.get("REACHLY_POSTGRES"), "Use pg_dump with PostgreSQL.")
    destination = destination.resolve()
    require(not destination.exists(), "Choose a new backup path.")
    with destination.open("xb"):
        pass
    destination.chmod(0o600)
    src, dst = sqlite3.connect(dbpath()), sqlite3.connect(destination)
    try:
        src.backup(dst)
        require(dst.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "Backup validation failed.")
    finally:
        src.close()
        dst.close()


def unpack(row: dict):
    return {
        **json.loads(row["data"]),
        "id": row["id"],
        "created": row["created"],
        "updated": row["updated"],
    }


class Space:
    """All record operations are scoped to the authenticated workspace."""

    def __init__(self, db: Connection, wid: str):
        self.db, self.id = db, wid
        info = db.one("SELECT demo,slug,settings,created FROM workspaces WHERE id=?", (wid,))
        require(info, "Sign in to continue.", 401)
        self.demo = bool(info["demo"])
        self.slug = info["slug"]
        self.created = info["created"]
        self.settings = json.loads(info["settings"])

    def update(self, **fields):
        self.settings.update(fields)
        self.db.execute("UPDATE workspaces SET settings=? WHERE id=?", (dump(self.settings), self.id))

    def all(self, kind: str, limit: int | None = None) -> list[dict]:
        sql = "SELECT * FROM records WHERE wid=? AND kind=? ORDER BY updated DESC, id"
        args = (self.id, kind)
        if limit:
            sql += " LIMIT ?"
            args += (int(limit),)
        return [unpack(r) for r in self.db.rows(sql, args)]

    def find(self, kind: str, identity: str):
        row = self.db.one(
            "SELECT * FROM records WHERE wid=? AND kind=? AND identity=?", (self.id, kind, identity)
        )
        return unpack(row) if row else None

    def get(self, kind: str, identifier: str, required=True) -> dict | None:
        row = self.db.one(
            "SELECT * FROM records WHERE wid=? AND kind=? AND id=?", (self.id, kind, identifier)
        )
        if required:
            require(row, f"This {kind} is unavailable. Refresh and try again.", 404)
        return unpack(row) if row else None

    def save(self, kind: str, item: dict, identity: str | None = None) -> dict:
        identifier = item.get("id") or uid()
        data = {k: v for k, v in item.items() if k not in ("id", "created", "updated")}
        self.db.execute(
            """
          INSERT INTO records(wid,kind,id,identity,data,created,updated) VALUES (?,?,?,?,?,?,?)
          ON CONFLICT(wid,kind,id) DO UPDATE SET data=excluded.data, updated=excluded.updated,
          identity=COALESCE(excluded.identity,records.identity)
          """,
            (self.id, kind, identifier, identity, dump(data), now(), now()),
        )
        return self.get(kind, identifier)

    def remove(self, kind: str, identifier: str):
        self.db.execute(
            "DELETE FROM records WHERE wid=? AND kind=? AND id=?", (self.id, kind, identifier)
        )

    def audit(self, action: str, detail: str = "", actor="owner"):
        self.save("audit", {"action": action, "detail": detail[:240], "actor": actor, "at": time.time()})

    def config(self, kind: str, required=False) -> dict:
        item = self.find("credential", kind)
        if required:
            require(item and not self.demo, "Connect this provider in Settings before continuing.")
        return open_secret(item["cipher"]) if item and not self.demo else {}

    def credentials(self, kind: str, config: dict):
        require(not self.demo, "Provider access is disabled in the demo.", 403)
        item = self.find("credential", kind) or {}
        self.save("credential", {**item, "provider": kind, "cipher": seal(config)}, kind)

    def enqueue(self, action, payload, due=None, dedup=None):
        identifier = uid()
        self.db.execute(
            """INSERT INTO jobs VALUES (?,?,?,?,?,'queued',0,?,0,0,'{}','',?,?)
                           ON CONFLICT(wid,dedup) DO NOTHING""",
            (identifier, self.id, action, dump(payload), dedup, due or now(), now(), now()),
        )
        if dedup:
            identifier = self.db.one("SELECT id FROM jobs WHERE wid=? AND dedup=?", (self.id, dedup))[
                "id"
            ]
        return identifier

    def jobs(self, limit=70):
        return [
            public_job(j)
            for j in self.db.rows(
                "SELECT * FROM jobs WHERE wid=? ORDER BY updated DESC,created DESC,id LIMIT ?",
                (self.id, limit),
            )
        ]


def public_job(row):
    return {
        **{
            k: row[k]
            for k in (
                "id",
                "action",
                "due",
                "attempts",
                "status",
                "progress",
                "error",
                "updated",
                "created",
            )
        },
        "result": json.loads(row["result"]),
    }


@contextmanager
def workspace(wid, write=True):
    with transaction(write) as db:
        yield Space(db, wid)
