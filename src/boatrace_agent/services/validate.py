"""Final verification of rendered explanations against source evidence and probabilities."""

import re

from boatrace_agent.schemas.inputs import EvidenceItem, TrifectaCandidate
from boatrace_agent.schemas.outputs import AnalysisPayload, RaceAnalysisOutput
from boatrace_agent.services.context import context_observations
from boatrace_agent.services.evidence import POST_CUTOFF_METRICS, exhibition_times
from boatrace_agent.services.ranking import top_tied_candidates
from boatrace_agent.services.render import (
    format_combination,
    format_difference_seconds,
    format_probability_percent,
    format_seconds,
)

COMBINATION_RE = re.compile(r"[1-6]-[1-6]-[1-6]")
BOAT_RE = re.compile(r"([1-6])号艇")
SECONDS_RE = re.compile(r"(\d+(?:\.\d+)?)秒")
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)%")
COUNT_RE = re.compile(r"(\d+)艇分")
CAUSAL_MARKERS = ("原因", "因果", "寄与", "だから予測", "ので予測確率", "ため予測確率")
POST_CUTOFF_WORDS = ("本番ST", "確定着順", "払戻", "締切後オッズ", "結果時気象")


class ExplanationValidationError(ValueError):
    pass


def _post_cutoff_value_leaked(value: float | str, joined: str) -> bool:
    if isinstance(value, str):
        return bool(value) and value in joined
    token = str(value)
    return re.search(rf"(?<![0-9]){re.escape(token)}(?![0-9号艇.\-])", joined) is not None


def _payload_texts(payload: AnalysisPayload) -> list[str]:
    texts = [payload.summary, *payload.limitations]
    texts.extend(item.text for item in payload.observations)
    return texts


def validate_explanation(
    output: RaceAnalysisOutput,
    ranked: list[TrifectaCandidate],
    accepted_evidence: list[EvidenceItem],
    excluded_post_cutoff: list[EvidenceItem],
) -> None:
    if output.status == "failed":
        if output.payload is not None:
            raise ExplanationValidationError("failed analyses must not publish explanation text")
        return

    if output.status not in {"ready", "fallback"}:
        raise ExplanationValidationError("published explanations must be ready or fallback")
    if output.payload is None:
        raise ExplanationValidationError("ready explanations require a payload")

    payload = output.payload
    texts = _payload_texts(payload)
    joined = "".join(texts)
    for marker in CAUSAL_MARKERS:
        if marker in joined:
            raise ExplanationValidationError(
                "explanation must not claim exhibition caused the prediction"
            )
    for word in POST_CUTOFF_WORDS:
        if word in joined:
            raise ExplanationValidationError(
                "post-cutoff facts must not appear in explanation text"
            )

    for item in excluded_post_cutoff:
        if _post_cutoff_value_leaked(item.value, joined):
            raise ExplanationValidationError("post-cutoff values leaked into explanation text")

    for item in excluded_post_cutoff:
        if item.metric in POST_CUTOFF_METRICS and item.metric in joined:
            raise ExplanationValidationError("post-cutoff metrics leaked into explanation text")

    top_tied = top_tied_candidates(ranked)
    expected_combos = {format_combination(item.combination) for item in top_tied}
    found_combos = set(COMBINATION_RE.findall(payload.summary))
    if found_combos != expected_combos:
        raise ExplanationValidationError("summary combinations do not match ranked predictions")

    expected_percent = format_probability_percent(top_tied[0].probability)
    found_percents = PERCENT_RE.findall(payload.summary)
    if found_percents != [expected_percent]:
        raise ExplanationValidationError("summary probability does not match source data")

    evidence_by_id = {item.evidence_id: item for item in accepted_evidence}
    times = exhibition_times(accepted_evidence)

    context = context_observations(accepted_evidence, ranked[0].combination)
    if context and payload.observations[-len(context) :] != context:
        raise ExplanationValidationError("unverified context")
    for observation in payload.observations:
        if not observation.evidence_ids:
            raise ExplanationValidationError("observations must cite evidence IDs")
        cited: list[EvidenceItem] = []
        for evidence_id in observation.evidence_ids:
            item = evidence_by_id.get(evidence_id)
            if item is None:
                raise ExplanationValidationError("observation cites unknown or excluded evidence")
            cited.append(item)

        cited_boats = {item.entry_number for item in cited}
        mentioned_boats = {int(boat) for boat in BOAT_RE.findall(observation.text)}
        if mentioned_boats and not mentioned_boats.issubset(cited_boats):
            raise ExplanationValidationError("observation boat numbers do not match cited evidence")

        if observation in context:
            continue
        cited_seconds = {format_seconds(item.value) for item in cited}
        mentioned_seconds = set(SECONDS_RE.findall(observation.text))
        extra_seconds = mentioned_seconds - cited_seconds
        if extra_seconds:
            if len(times) == 6 and "平均より" in observation.text:
                numeric = {boat: float(item.value) for boat, item in times.items()}
                expected_diff = format_difference_seconds(
                    (sum(numeric.values()) / 6.0) - min(numeric.values())
                )
                if extra_seconds != {expected_diff}:
                    raise ExplanationValidationError(
                        "derived exhibition difference does not match source times"
                    )
            else:
                raise ExplanationValidationError("observation times do not match cited evidence")

    present = len(times)
    if present < 6:
        if "最も速い" in joined or "全艇" in payload.summary:
            raise ExplanationValidationError("incomplete exhibition must not assert a full ranking")
        counts = COUNT_RE.findall(joined)
        if str(present) not in counts:
            raise ExplanationValidationError(
                "incomplete exhibition must report how many boats are present"
            )
    else:
        numeric = {boat: float(item.value) for boat, item in times.items()}
        fastest = min(numeric.values())
        fastest_boats = {boat for boat, value in numeric.items() if value == fastest}
        ranking_obs = [item for item in payload.observations if "最も速い" in item.text]
        if len(ranking_obs) != 1:
            raise ExplanationValidationError("complete exhibition must report the fastest boat")
        mentioned = {int(boat) for boat in BOAT_RE.findall(ranking_obs[0].text)}
        if mentioned != fastest_boats:
            raise ExplanationValidationError("fastest boat numbers do not match exhibition times")
        if format_seconds(fastest) not in ranking_obs[0].text:
            raise ExplanationValidationError("fastest exhibition time does not match evidence")
        if len(fastest_boats) > 1 and "同率" not in ranking_obs[0].text:
            raise ExplanationValidationError(
                "tied fastest exhibition times must be reported as ties"
            )
