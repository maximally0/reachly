"""Separate desktop processes must never share a worker store by accident."""

import subprocess
import sys
from pathlib import Path

import pytest

from desktop.launcher import AlreadyRunning, exclusive_store

ROOT = Path(__file__).resolve().parents[1]


def test_second_instance_refused_and_other_profile_independent(tmp_path):
    with exclusive_store(tmp_path):
        with pytest.raises(AlreadyRunning), exclusive_store(tmp_path):
            pytest.fail("Shared the same database")
        with exclusive_store(tmp_path / "independent"):
            pass
    with exclusive_store(tmp_path):
        assert (tmp_path / "desktop.lock").is_file()


def test_crash_releases_lock_without_removing_state(tmp_path):
    script = """
from desktop.launcher import exclusive_store
from pathlib import Path
import os, sys
with exclusive_store(Path(sys.argv[1])):
    print('ready', flush=True)
    sys.stdin.readline()
    os._exit(7)
"""
    with subprocess.Popen(
        [sys.executable, "-c", script, str(tmp_path)],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as other:
        try:
            assert other.stdout.readline().strip() == "ready"
            with pytest.raises(AlreadyRunning), exclusive_store(tmp_path):
                pytest.fail("An active desktop store was reused")
        finally:
            other.communicate("exit\n", timeout=20)
    assert other.returncode == 7
    with exclusive_store(tmp_path):
        assert (tmp_path / "desktop.lock").is_file()
