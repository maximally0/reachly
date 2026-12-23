"""Upgrade real SQLite files and prove failed schema changes roll back."""

import json
import sqlite3
from contextlib import closing

import pytest

from engine import store


@pytest.fixture
def data(monkeypatch, tmp_path):
    monkeypatch.setenv("REACHLY_DATA", str(tmp_path))
    for key in ["REACHLY_POSTGRES", "REACHLY_KEY"]:
        monkeypatch.delenv(key, raising=False)
    return tmp_path


def legacy():
    with closing(sqlite3.connect(store.dbpath())) as con:
        con.executescript(
            "CREATE TABLE versions (version INTEGER PRIMARY KEY); INSERT INTO versions VALUES(1);"
            + store.MIGRATIONS[0]
        )
        con.execute(
            "INSERT INTO workspaces VALUES(?,?,?,?,?,?)", ("example", "example", "hash", 0, "{}", 1)
        )
        con.commit()


def test_upgrade_keeps_rows_and_encrypted_provider(data):
    legacy()
    store.key(create=True)
    with store.workspace("example") as s:
        s.credentials("directory", {"api_key": "fictional"})
        s.enqueue("discover", {"query": "design studios"})
    store.initialize()
    store.initialize()
    with store.workspace("example", False) as s:
        assert s.config("directory")["api_key"] == "fictional"
        assert len(s.jobs()) == 1
        assert s.db.one("SELECT COUNT(*) AS n FROM versions")["n"] == len(store.MIGRATIONS)
        assert not s.db.rows("PRAGMA foreign_key_check")
        assert not s.db.rows("SELECT * FROM oauth")


def test_migration_failure_is_atomic(data, monkeypatch):
    legacy()
    monkeypatch.setattr(
        store, "MIGRATIONS", [*store.MIGRATIONS, "CREATE TABLE part(id TEXT); INVALID SQL;"]
    )
    with pytest.raises(sqlite3.OperationalError):
        store.initialize()
    with store.transaction(False) as con:
        assert con.rows("SELECT version FROM versions") == [{"version": 1}]
        assert not con.rows("SELECT name FROM sqlite_master WHERE name IN ('part','oauth','guard')")
        assert con.one("SELECT id FROM workspaces")["id"] == "example"


@pytest.mark.parametrize("new_version", [0, 9999])
def test_unsupported_schema_fails_closed(data, new_version):
    legacy()
    with store.transaction() as con:
        con.execute("UPDATE versions SET version=?", (new_version,))
    with pytest.raises(store.Problem):
        store.initialize()
    assert not (data / "vault.key").exists()


def test_key_loss_never_generates_replacement(data):
    store.initialize()
    original = data / "vault.key"
    safe = data / "protected-copy"
    original.rename(safe)
    with pytest.raises(RuntimeError, match="Restore the original"):
        store.initialize()
    assert not original.exists()
    safe.rename(original)
    store.initialize()


def test_pre_marker_key_loss_rolls_back_upgrade(data):
    legacy()
    fake = json.dumps({"provider": "directory", "cipher": "unusable"})
    with store.transaction() as con:
        con.execute(
            "INSERT INTO records VALUES(?,?,?,?,?,?,?)",
            ("example", "credential", "one", "directory", fake, 1, 1),
        )
    with pytest.raises(RuntimeError, match="Restore the original"):
        store.initialize()
    assert not (data / "vault.key").exists()
    with store.transaction(False) as con:
        assert con.rows("SELECT version FROM versions") == [{"version": 1}]
