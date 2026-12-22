"""Synthetic 120-combination fixtures. No real race, prediction, or crawler data."""

from __future__ import annotations

from copy import deepcopy
from itertools import permutations
from typing import Any

PREDICTION_AT = "2026-12-19T11:35:00Z"
AVAILABLE_AT = "2026-12-19T11:32:00Z"
FUTURE_AT = "2026-12-19T11:36:00Z"
ALL_COMBINATIONS = tuple(permutations((1, 2, 3, 4, 5, 6), 3))


def _normalize_probabilities(weights: list[float]) -> list[float]:
    total = sum(weights)
    probabilities = [weight / total for weight in weights]
    probabilities[-1] = 1.0 - sum(probabilities[:-1])
    return probabilities


def _combinations_from_probabilities(probabilities: list[float]) -> list[dict[str, Any]]:
    return [
        {"combination": list(combination), "probability": probability}
        for combination, probability in zip(ALL_COMBINATIONS, probabilities, strict=True)
    ]


def _base_probabilities() -> list[float]:
    weights = [1.0] * len(ALL_COMBINATIONS)
    preferred = ALL_COMBINATIONS.index((1, 3, 2))
    weights[preferred] = 12.0
    return _normalize_probabilities(weights)


def _exhibition_evidence(
    times: dict[int, float], available_at: str = AVAILABLE_AT
) -> list[dict[str, Any]]:
    return [
        {
            "evidence_id": f"e{boat}",
            "metric": "exhibition_time_sec",
            "entry_number": boat,
            "value": times[boat],
            "unit": "s",
            "source_table": "entry_previews",
            "fetch_id": str(870 + boat),
            "available_at_utc": available_at,
        }
        for boat in sorted(times)
    ]


def valid_prediction() -> dict[str, Any]:
    times = {1: 6.72, 2: 6.80, 3: 6.68, 4: 6.91, 5: 6.85, 6: 6.77}
    return {
        "prediction_id": "pred_001",
        "race_id": "48201",
        "prediction_at_utc": PREDICTION_AT,
        "combinations": _combinations_from_probabilities(_base_probabilities()),
        "evidence": _exhibition_evidence(times),
        "missing": ["original_exhibitions"],
    }


def tied_prediction() -> dict[str, Any]:
    payload = valid_prediction()
    payload["prediction_id"] = "pred_tie"
    weights = [1.0] * len(ALL_COMBINATIONS)
    weights[ALL_COMBINATIONS.index((1, 2, 3))] = 10.0
    weights[ALL_COMBINATIONS.index((1, 3, 2))] = 10.0
    payload["combinations"] = _combinations_from_probabilities(_normalize_probabilities(weights))
    payload["evidence"] = _exhibition_evidence(
        {1: 6.70, 2: 6.70, 3: 6.80, 4: 6.90, 5: 6.85, 6: 6.88}
    )
    return payload


def missing_exhibition_prediction() -> dict[str, Any]:
    payload = valid_prediction()
    payload["prediction_id"] = "pred_missing"
    payload["evidence"] = _exhibition_evidence({1: 6.72, 2: 6.80, 3: 6.68, 4: 6.91})
    payload["missing"] = ["original_exhibitions", "exhibition_times"]
    return payload


def future_evidence_prediction() -> dict[str, Any]:
    payload = valid_prediction()
    payload["prediction_id"] = "pred_future"
    payload["evidence"][0]["available_at_utc"] = FUTURE_AT
    return payload


def post_cutoff_prediction() -> dict[str, Any]:
    payload = valid_prediction()
    payload["prediction_id"] = "pred_cutoff"
    payload["evidence"].extend(
        [
            {
                "evidence_id": "post_st",
                "metric": "actual_st",
                "entry_number": 1,
                "value": 0.12,
                "unit": "s",
                "source_table": "race_results",
                "fetch_id": "901",
                "available_at_utc": AVAILABLE_AT,
            },
            {
                "evidence_id": "post_finish",
                "metric": "confirmed_finish",
                "entry_number": 3,
                "value": 99,
                "unit": None,
                "source_table": "race_results",
                "fetch_id": "902",
                "available_at_utc": AVAILABLE_AT,
            },
            {
                "evidence_id": "post_weather",
                "metric": "result_weather",
                "entry_number": 1,
                "value": "rain",
                "unit": None,
                "source_table": "race_results",
                "fetch_id": "903",
                "available_at_utc": AVAILABLE_AT,
            },
            {
                "evidence_id": "post_payout",
                "metric": "payouts",
                "entry_number": 1,
                "value": 1840,
                "unit": "yen",
                "source_table": "payouts",
                "fetch_id": "904",
                "available_at_utc": AVAILABLE_AT,
            },
            {
                "evidence_id": "post_odds",
                "metric": "post_cutoff_odds",
                "entry_number": 1,
                "value": 12.4,
                "unit": None,
                "source_table": "odds",
                "fetch_id": "905",
                "available_at_utc": AVAILABLE_AT,
            },
        ]
    )
    return payload


def probability_sum_mismatch_prediction() -> dict[str, Any]:
    payload = valid_prediction()
    payload["prediction_id"] = "pred_sum"
    payload["combinations"] = deepcopy(payload["combinations"])
    payload["combinations"][0]["probability"] += 0.01
    return payload


def missing_combinations_prediction() -> dict[str, Any]:
    payload = valid_prediction()
    payload["prediction_id"] = "pred_incomplete"
    payload["combinations"] = payload["combinations"][:-1]
    return payload
