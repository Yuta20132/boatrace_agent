import json

from typer.testing import CliRunner

from boatrace_agent.cli import app
from tests.fixtures.synthetic import (
    future_evidence_prediction,
    missing_exhibition_prediction,
    tied_prediction,
    valid_prediction,
)


def _write_fixture(tmp_path, payload: dict) -> str:
    path = tmp_path / "prediction.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def test_cli_dry_run_returns_validated_json(tmp_path) -> None:
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "analyze",
            "--prediction-id",
            "pred_001",
            "--dry-run",
            "--input",
            _write_fixture(tmp_path, valid_prediction()),
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["prediction_id"] == "pred_001"
    assert payload["status"] == "ready"
    assert payload["payload"]["summary"]


def test_cli_dry_run_covers_ties_missing_and_future(tmp_path) -> None:
    runner = CliRunner()

    tied = runner.invoke(
        app,
        [
            "analyze",
            "--prediction-id",
            "pred_tie",
            "--dry-run",
            "--input",
            _write_fixture(tmp_path, tied_prediction()),
        ],
    )
    assert tied.exit_code == 0
    tied_payload = json.loads(tied.stdout)
    assert tied_payload["status"] == "ready"
    assert "同率" in tied_payload["payload"]["summary"]

    missing = runner.invoke(
        app,
        [
            "analyze",
            "--prediction-id",
            "pred_missing",
            "--dry-run",
            "--input",
            _write_fixture(tmp_path, missing_exhibition_prediction()),
        ],
    )
    assert missing.exit_code == 0
    missing_payload = json.loads(missing.stdout)
    joined = "".join(
        item["text"] for item in missing_payload["payload"]["observations"]
    ) + "".join(missing_payload["payload"]["limitations"])
    assert "4艇分" in joined
    assert "最も速い" not in joined

    future = runner.invoke(
        app,
        [
            "analyze",
            "--prediction-id",
            "pred_future",
            "--dry-run",
            "--input",
            _write_fixture(tmp_path, future_evidence_prediction()),
        ],
    )
    assert future.exit_code == 0
    future_payload = json.loads(future.stdout)
    assert future_payload["status"] == "failed"
    assert future_payload["payload"] is None
    assert future_payload["error_code"] == "future_evidence"
    assert "summary" not in json.dumps(future_payload["payload"])


def test_dry_run_does_not_write_db_or_call_llm(tmp_path, monkeypatch) -> None:
    def fail_db(*_args, **_kwargs):
        raise AssertionError("dry-run must not open a database connection")

    def fail_llm(*_args, **_kwargs):
        raise AssertionError("dry-run must not call an LLM")

    monkeypatch.setattr("sqlalchemy.create_engine", fail_db)
    monkeypatch.setattr("sqlalchemy.engine.create.create_engine", fail_db)
    monkeypatch.setattr("boatrace_agent.clients.llm.LLMClient.select", fail_llm)
    monkeypatch.setattr("boatrace_agent.clients.llm.LLMClient.__init__", fail_llm)

    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "analyze",
            "--prediction-id",
            "pred_001",
            "--dry-run",
            "--input",
            _write_fixture(tmp_path, valid_prediction()),
        ],
    )
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["status"] == "ready"
