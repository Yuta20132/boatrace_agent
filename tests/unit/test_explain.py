from boatrace_agent.jobs.analyze import explain_prediction
from tests.fixtures.synthetic import (
    future_evidence_prediction,
    missing_combinations_prediction,
    missing_exhibition_prediction,
    post_cutoff_prediction,
    probability_sum_mismatch_prediction,
    tied_prediction,
    valid_prediction,
)


def test_valid_fixture_returns_ready_validated_json() -> None:
    output = explain_prediction(valid_prediction())
    assert output.status == "ready"
    assert output.payload is not None
    dumped = output.model_dump(mode="json")
    assert dumped["prediction_id"] == "pred_001"
    assert "1-3-2" in dumped["payload"]["summary"]
    assert "3号艇" in "".join(item["text"] for item in dumped["payload"]["observations"])
    observations = "".join(item["text"] for item in dumped["payload"]["observations"])
    assert "6.68" in observations
    assert "6.80" in observations
    joined = dumped["payload"]["summary"] + "".join(dumped["payload"]["limitations"])
    assert "原因" not in joined
    assert "独自展示" in "".join(dumped["payload"]["limitations"])


def test_tied_prediction_and_exhibition_are_reported() -> None:
    output = explain_prediction(tied_prediction())
    assert output.status == "ready"
    assert output.payload is not None
    assert "1-2-3" in output.payload.summary
    assert "1-3-2" in output.payload.summary
    assert "同率" in output.payload.summary
    ranking = [item.text for item in output.payload.observations if "最も速い" in item.text]
    assert ranking
    assert "1号艇" in ranking[0]
    assert "2号艇" in ranking[0]
    assert "同率" in ranking[0]


def test_missing_exhibition_reports_count_without_full_ranking() -> None:
    output = explain_prediction(missing_exhibition_prediction())
    assert output.status == "ready"
    assert output.payload is not None
    texts = [item.text for item in output.payload.observations] + output.payload.limitations
    joined = "".join(texts)
    assert "4艇分" in joined
    assert "最も速い" not in joined
    assert "全艇の順位は断定できません" in joined


def test_future_evidence_fails_without_explanation_text() -> None:
    output = explain_prediction(future_evidence_prediction())
    assert output.status == "failed"
    assert output.error_code == "future_evidence"
    assert output.payload is None


def test_invalid_prediction_fails_without_explanation_text() -> None:
    for payload in (probability_sum_mismatch_prediction(), missing_combinations_prediction()):
        output = explain_prediction(payload)
        assert output.status == "failed"
        assert output.error_code == "invalid_prediction"
        assert output.payload is None


def test_post_cutoff_values_do_not_appear_in_explanation() -> None:
    output = explain_prediction(post_cutoff_prediction())
    assert output.status == "ready"
    assert output.payload is not None
    joined = (
        output.payload.summary
        + "".join(item.text for item in output.payload.observations)
        + "".join(output.payload.limitations)
    )
    assert "0.12" not in joined
    assert "1840" not in joined
    assert "12.4" not in joined
    assert "rain" not in joined
    assert "締切後に確定する情報は解説に使用していません。" in output.payload.limitations
