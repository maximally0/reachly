"""Launcher diagnostics stay clear on success and complete on failure."""

import subprocess

import pytest

from scripts import start

KNOWN = """npm warn ERESOLVE overriding peer dependency
npm warn While resolving: eslint-plugin-import@2.32.0
npm warn Found: eslint@10.17.0
npm warn node_modules/eslint
npm warn   dev eslint@"^10" from the root project
npm warn
npm warn Could not resolve dependency:
npm warn peer eslint@"^8 || ^9" from eslint-plugin-import@2.32.0
npm warn
npm warn Conflicting peer dependency: eslint@9.39.5
"""


def installer(tmp_path, monkeypatch, text="", status=0):
    def npm(command, **kwargs):
        assert command == ["npm", "ci", "--ignore-scripts", "--no-fund", "--no-audit"]
        return subprocess.CompletedProcess(command, status, stderr=text)

    monkeypatch.setattr(start, "ROOT", tmp_path)
    monkeypatch.setattr(start.subprocess, "run", npm)
    return tmp_path / ".cache" / "npm-peer-warnings.log"


def test_known_lint_notice_kept_locally(tmp_path, monkeypatch, capsys):
    text = KNOWN + KNOWN.replace("plugin-import", "plugin-react")
    log = installer(tmp_path, monkeypatch, text)
    start.install("npm")
    capture = capsys.readouterr()
    assert "ESLint 10" in capture.out and not capture.err
    assert log.read_text(encoding="utf8") == text


@pytest.mark.parametrize(
    "text",
    [KNOWN + "npm warn deprecated another-package\n", KNOWN.replace("plugin-import", "plugin-other")],
)
def test_unrelated_warnings_are_visible(tmp_path, monkeypatch, capsys, text):
    log = installer(tmp_path, monkeypatch, text)
    start.install("npm")
    assert capsys.readouterr().err.strip() == text.strip()
    assert not log.exists()


def test_failed_install_prints_the_original_message(tmp_path, monkeypatch, capsys):
    text = KNOWN + "npm error network unavailable"
    log = installer(tmp_path, monkeypatch, text, 1)
    with pytest.raises(SystemExit, match="installation failed"):
        start.install("npm")
    assert capsys.readouterr().err.strip() == text
    assert not log.exists()
