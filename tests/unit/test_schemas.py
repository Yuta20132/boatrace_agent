import math

import pytest
from pydantic import ValidationError

from boatrace_agent.schemas.inputs import PredictionInput, PredictionSetInput, TrifectaCandidate
from tests.fixtures.synthetic import (
    missing_combinations_prediction,
    probability_sum_mismatch_prediction,
    valid_prediction,
)


def test_trifecta_candidate_rejects_invalid_boats() -> None:
    with pytest.raises(ValidationError):
        TrifectaCandidate(combination=(1, 1, 2), probability=0.1)
    with pytest.raises(ValidationError):
        TrifectaCandidate(combination=(1, 2, 7), probability=0.1)
    with pytest.raises(ValidationError):
        TrifectaCandidate(combination=(0, 2, 3), probability=0.1)


def test_trifecta_candidate_rejects_non_finite_probability() -> None:
    with pytest.raises(ValidationError):
        TrifectaCandidate(combination=(1, 2, 3), probability=math.inf)
    with pytest.raises(ValidationError):
        TrifectaCandidate(combination=(1, 2, 3), probability=math.nan)


def test_prediction_set_accepts_valid_120_combinations() -> None:
    prediction = PredictionSetInput.model_validate(valid_prediction())
    assert len(prediction.combinations) == 120
    assert prediction.prediction_id == "pred_001"


def test_prediction_set_rejects_probability_sum_mismatch() -> None:
    with pytest.raises(ValidationError):
        PredictionSetInput.model_validate(probability_sum_mismatch_prediction())


def test_prediction_set_rejects_missing_combinations() -> None:
    with pytest.raises(ValidationError):
        PredictionSetInput.model_validate(missing_combinations_prediction())


def test_prediction_set_rejects_duplicate_combinations() -> None:
    payload = valid_prediction()
    payload["combinations"][1] = payload["combinations"][0]
    with pytest.raises(ValidationError):
        PredictionSetInput.model_validate(payload)


def test_summary_prediction_input_remains_separate() -> None:
    summary = PredictionInput.model_validate(
        {
            "prediction_id": "pred_001",
            "race_id": "48201",
            "prediction_at_utc": "2026-12-19T11:35:00Z",
            "top": [{"combination": [1, 3, 2], "probability": 0.084}],
            "evidence": [],
            "missing": ["original_exhibitions"],
        }
    )
    assert summary.top[0].combination == (1, 3, 2)
    with pytest.raises(ValidationError):
        PredictionSetInput.model_validate(summary.model_dump())
