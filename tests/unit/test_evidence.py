from datetime import UTC, datetime

from boatrace_agent.schemas.inputs import EvidenceItem, PredictionSetInput
from boatrace_agent.services.evidence import check_evidence
from tests.fixtures.synthetic import (
    future_evidence_prediction,
    post_cutoff_prediction,
    valid_prediction,
)


def test_future_available_at_fails_without_accepted_evidence() -> None:
    prediction = PredictionSetInput.model_validate(future_evidence_prediction())
    result = check_evidence(prediction.evidence, prediction.prediction_at_utc)
    assert result.failed is True
    assert result.error_code == "future_evidence"
    assert result.accepted == []


def test_post_cutoff_metrics_are_excluded() -> None:
    prediction = PredictionSetInput.model_validate(post_cutoff_prediction())
    result = check_evidence(prediction.evidence, prediction.prediction_at_utc)
    assert result.failed is False
    assert {item.metric for item in result.excluded_post_cutoff} == {
        "actual_st",
        "confirmed_finish",
        "result_weather",
        "payouts",
        "post_cutoff_odds",
    }
    assert all(item.metric == "exhibition_time_sec" for item in result.accepted)


def test_wrong_unit_fails() -> None:
    prediction = PredictionSetInput.model_validate(valid_prediction())
    broken = prediction.evidence[0].model_copy(update={"unit": "ms"})
    result = check_evidence([broken, *prediction.evidence[1:]], prediction.prediction_at_utc)
    assert result.failed is True
    assert result.error_code == "invalid_evidence"


def test_available_at_equal_to_reference_is_accepted() -> None:
    item = EvidenceItem(
        evidence_id="e1",
        metric="exhibition_time_sec",
        entry_number=1,
        value=6.72,
        unit="s",
        source_table="entry_previews",
        fetch_id="871",
        available_at_utc=datetime(2026, 12, 19, 11, 35, tzinfo=UTC),
    )
    result = check_evidence([item], datetime(2026, 12, 19, 11, 35, tzinfo=UTC))
    assert result.failed is False
    assert len(result.accepted) == 1
