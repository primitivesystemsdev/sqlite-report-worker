"""Run the generated Typer commands against a disposable local queue."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli_app.cli import app
from cli_app.commands import reports

runner = CliRunner()


def report(*args: str, ok: bool = True) -> str:
    result = runner.invoke(app, ["report", *args])
    assert result.exit_code == (0 if ok else 1), result.output
    return result.stdout


def test_recover_one_report(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(reports, "ROOT", tmp_path.resolve())
    db = tmp_path / "invoice-reports.sqlite"
    earlier = ("october", "125", "125")
    batch = ("november", "125", "50", "75", "200")

    assert "check" in report("--help")
    report("check", *batch, ok=False)
    assert not db.exists()
    report("init")
    report("save", *earlier)
    report("save", *batch)  # Lose the reply.

    before = db.read_bytes()
    report("init", ok=False)
    pending = json.loads(report("check", *batch))
    assert pending["id"] == "november" and pending["state"] == "pending"
    for command in ("save", "check", "work"):
        report(command, "november", "125", "125", ok=False)
    assert db.read_bytes() == before

    report("work", *batch)  # Lose the worker reply too.
    done = json.loads(report("check", *batch))
    assert done == {**pending, "state": "succeeded", "result": {"minimumInvoices": 2}}
    assert json.loads(report("work", *batch)) == done
    assert json.loads(report("check", *earlier))["state"] == "pending"

    elsewhere = tmp_path / "another project"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    report("init", ok=False)
    report("check", *batch, ok=False)
    assert not list(elsewhere.iterdir())
