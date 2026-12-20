import json
from pathlib import Path

from typer.testing import CliRunner

from boatrace_agent.cli import app
from boatrace_agent.config import load_yaml_config
from boatrace_agent.schemas import PredictionInput, RaceAnalysisOutput
from tests.fixtures.synthetic import valid_prediction


def test_load_base_config() -> None:
    cfg = load_yaml_config(Path("configs/base.yaml"))
    assert cfg["prediction"]["expected_combinations"] == 120
    assert cfg["llm"]["enabled"] is False


def test_schemas_smoke() -> None:
    pred = PredictionInput.model_validate(
        {
            "prediction_id": "pred_001",
            "race_id": "48201",
            "prediction_at_utc": "2026-12-19T11:35:00Z",
            "top": [{"combination": [1, 3, 2], "probability": 0.084}],
            "evidence": [
                {
                    "evidence_id": "e1",
                    "metric": "exhibition_time_sec",
                    "entry_number": 1,
                    "value": 6.72,
                    "unit": "s",
                    "source_table": "entry_previews",
                    "fetch_id": "871",
                    "available_at_utc": "2026-12-19T11:32:00Z",
                }
            ],
            "missing": ["original_exhibitions"],
        }
    )
    assert pred.prediction_id == "pred_001"

    out = RaceAnalysisOutput.model_validate(
        {
            "analysis_id": "ana_001",
            "prediction_id": "pred_001",
            "status": "ready",
            "published_at_utc": "2026-12-19T11:35:12Z",
            "payload": {
                "summary": "3連単の予測確率は1-3-2が最も高く、8.4%です。",
                "observations": [
                    {"text": "1号艇の通常展示タイムは6.72秒です。", "evidence_ids": ["e1"]}
                ],
                "limitations": ["独自展示は基準時刻までに確認できませんでした。"],
            },
        }
    )
    assert out.status == "ready"


def test_cli_analyze_dry_run(tmp_path) -> None:
    fixture = tmp_path / "pred_001.json"
    fixture.write_text(json.dumps(valid_prediction()), encoding="utf-8")
    runner = CliRunner()
    result = runner.invoke(
        app,
        ["analyze", "--prediction-id", "pred_001", "--dry-run", "--input", str(fixture)],
    )
    assert result.exit_code == 0
    assert "pred_001" in result.stdout
