"""Run the example as a contributor would and check every published template."""

import io
import json
from pathlib import Path

import pytest

from engine.auth import create
from engine.crm import save_candidate
from engine.flows import Workflow
from engine.sources import SourceError
from engine.store import initialize, transaction, workspace
from examples.partner_directory import discover

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "examples/partners.csv").read_text(encoding="utf-8")
QUERY = "US design studios with 5–30 employees"


def test_directory_to_workspace(tmp_path, monkeypatch):
    for key in ["REACHLY_KEY", "REACHLY_POSTGRES", "REACHLY_SETUP_CODE"]:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("REACHLY_DATA", str(tmp_path))
    rows = discover(QUERY, stream=io.StringIO(SOURCE))
    assert len(rows) == 2 and rows[0]["domain"] == "loop.example"
    assert rows[0]["employees"] == 14 and rows[0]["score"] > rows[1]["score"]
    assert "Headcount unknown" in rows[1]["reasons"]
    assert discover(QUERY, stream=io.StringIO(SOURCE), limit=1) == rows[:1]
    initialize()
    with transaction() as con:
        wid = create(con, "directory", "My directory").id
    with workspace(wid) as s:
        record, saved = save_candidate(s, rows[0], "Studio shortlist")
        assert saved and record["source"] == "Partner directory record 2"
        assert record["verification"] == "unchecked"
        assert record["score"] == rows[0]["score"] and record["email"] == ""
        assert save_candidate(s, rows[0], "Reviewed")[1] is False
        assert s.all("lead")[0]["tags"] == ["Studio shortlist", "Reviewed"]


@pytest.mark.parametrize(
    "data",
    [
        "name,domain,password",
        SOURCE.replace("14", "-1"),
        SOURCE.replace("loop.example", "person@loop.example"),
        SOURCE + "missing,columns",
        SOURCE + ("x" * 1_000_001),
    ],
)
def test_fail_closed_directory(data):
    with pytest.raises(SourceError) as result:
        discover(QUERY, stream=io.StringIO(data))
    assert "loop.example" not in str(result.value)


@pytest.mark.parametrize("limit", [False, 0, 31, 4.5])
def test_bounded_limit(limit):
    with pytest.raises(SourceError):
        discover(QUERY, stream=io.StringIO(SOURCE), limit=limit)


def test_gallery_presence_and_schema():
    files = sorted((ROOT / "public/templates").glob("*.json"))
    catalogue = (ROOT / "src/lib/templates.ts").read_text(encoding="utf-8")
    assert len(files) >= 8 and len(files) == catalogue.count("slug:")
    for path in files:
        assert f'slug: "{path.stem}"' in catalogue
        assert f'/templates/{path.name}"' in catalogue
        data = json.loads(path.read_text(encoding="utf-8"))
        assert Workflow.model_validate(data).interval == 0
        text = json.dumps(data).lower()
        assert not any(key in text for key in ["@", "https://", "http://", "rl_", "api_key", "password"])
