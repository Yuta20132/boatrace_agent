"""Evidence timestamp, unit, and boat number validation."""

from dataclasses import dataclass
from datetime import UTC, datetime
from math import isfinite

from boatrace_agent.schemas.inputs import EvidenceItem

EXHIBITION_TIME_METRIC = "exhibition_time_sec"
EXHIBITION_TIME_UNIT = "s"

ALLOWED_METRICS: dict[str, str] = {
    EXHIBITION_TIME_METRIC: EXHIBITION_TIME_UNIT,
}

POST_CUTOFF_METRICS = frozenset(
    {
        "actual_st",
        "start_timing",
        "production_st",
        "honban_st",
        "finish_order",
        "confirmed_finish",
        "result_rank",
        "result_weather",
        "weather_result",
        "payout",
        "payouts",
        "post_cutoff_odds",
        "odds_after_cutoff",
    }
)


@dataclass(frozen=True)
class EvidenceCheckResult:
    accepted: list[EvidenceItem]
    excluded_post_cutoff: list[EvidenceItem]
    failed: bool
    error_code: str | None = None


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _numeric_value(value: float | str) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
        return number if isfinite(number) else None
    if isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            return None
        return number if isfinite(number) else None
    return None


def check_evidence(
    evidence: list[EvidenceItem],
    prediction_at_utc: datetime,
) -> EvidenceCheckResult:
    reference = _as_utc(prediction_at_utc)
    accepted: list[EvidenceItem] = []
    excluded: list[EvidenceItem] = []
    seen_ids: set[str] = set()
    seen_exhibition_boats: set[int] = set()

    for item in evidence:
        if not item.evidence_id or item.evidence_id in seen_ids:
            return EvidenceCheckResult([], [], True, "invalid_evidence")
        seen_ids.add(item.evidence_id)

        if item.entry_number < 1 or item.entry_number > 6:
            return EvidenceCheckResult([], [], True, "invalid_evidence")

        if item.available_at_utc is None:
            return EvidenceCheckResult([], [], True, "future_evidence")

        available_at = _as_utc(item.available_at_utc)
        if available_at > reference:
            return EvidenceCheckResult([], [], True, "future_evidence")

        if item.metric in POST_CUTOFF_METRICS:
            excluded.append(item)
            continue

        expected_unit = ALLOWED_METRICS.get(item.metric)
        if expected_unit is None:
            return EvidenceCheckResult([], [], True, "invalid_evidence")
        if item.unit != expected_unit:
            return EvidenceCheckResult([], [], True, "invalid_evidence")

        if item.metric == EXHIBITION_TIME_METRIC:
            numeric = _numeric_value(item.value)
            if numeric is None or numeric <= 0:
                return EvidenceCheckResult([], [], True, "invalid_evidence")
            if item.entry_number in seen_exhibition_boats:
                return EvidenceCheckResult([], [], True, "invalid_evidence")
            seen_exhibition_boats.add(item.entry_number)

        accepted.append(item)

    return EvidenceCheckResult(accepted, excluded, False, None)


def exhibition_times(evidence: list[EvidenceItem]) -> dict[int, EvidenceItem]:
    times: dict[int, EvidenceItem] = {}
    for item in evidence:
        if item.metric == EXHIBITION_TIME_METRIC:
            times[item.entry_number] = item
    return times
