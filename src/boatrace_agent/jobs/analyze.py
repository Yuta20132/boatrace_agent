"""Job orchestration for analyzing a prediction or processing pending predictions."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from boatrace_agent.config import load_yaml_config
from boatrace_agent.schemas.inputs import PredictionSetInput
from boatrace_agent.schemas.outputs import RaceAnalysisOutput
from boatrace_agent.services.context import context_observations
from boatrace_agent.services.evidence import check_evidence
from boatrace_agent.services.ranking import rank_combinations
from boatrace_agent.services.render import render_payload
from boatrace_agent.services.selection import select_fixed_rules
from boatrace_agent.services.validate import validate_explanation


@dataclass(frozen=True)
class AnalyzeResult:
    prediction_id: str
    dry_run: bool
    status: str
    output: RaceAnalysisOutput | None = None


def _failed(prediction_id: str, error_code: str) -> RaceAnalysisOutput:
    return RaceAnalysisOutput(
        analysis_id=f"ana_{prediction_id}",
        prediction_id=prediction_id,
        status="failed",
        published_at_utc=None,
        payload=None,
        error_code=error_code,
    )


def load_prediction_payload(input_path: Path) -> dict:
    with input_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise TypeError("prediction input must be a JSON object")
    return payload


def explain_prediction(
    payload: dict,
    *,
    prediction_id: str | None = None,
    dry_run: bool = True,
) -> RaceAnalysisOutput:
    """Generate a validated explanation from in-memory or fixture input.

    Dry-run never writes the database and never calls an external LLM.
    """
    if not dry_run:
        raise RuntimeError("Persistent analyze is not implemented in this slice; use --dry-run")

    resolved_id = prediction_id or str(payload.get("prediction_id") or "unknown")
    try:
        prediction = PredictionSetInput.model_validate(payload)
    except ValidationError:
        return _failed(resolved_id, "invalid_prediction")

    if prediction_id is not None and prediction.prediction_id != prediction_id:
        return _failed(prediction_id, "invalid_prediction")

    ranked = rank_combinations(prediction.combinations)
    evidence_result = check_evidence(prediction.evidence, prediction.prediction_at_utc)
    if evidence_result.failed:
        return _failed(prediction.prediction_id, evidence_result.error_code or "invalid_evidence")

    config = load_yaml_config()
    top_k = int(config.get("prediction", {}).get("top_k", 5))
    selection = select_fixed_rules(
        ranked=ranked,
        accepted_evidence=evidence_result.accepted,
        missing=prediction.missing,
        excluded_post_cutoff=evidence_result.excluded_post_cutoff,
        top_k=top_k,
    )
    payload_model = render_payload(selection)
    output = RaceAnalysisOutput(
        analysis_id=f"ana_{prediction.prediction_id}",
        prediction_id=prediction.prediction_id,
        status="ready",
        published_at_utc=None,
        payload=payload_model,
        error_code=None,
    )
    try:
        payload_model.observations.extend(
            context_observations(evidence_result.accepted, ranked[0].combination)
        )
        validated = RaceAnalysisOutput.model_validate(output.model_dump())
        validate_explanation(
            validated,
            ranked=ranked,
            accepted_evidence=evidence_result.accepted,
            excluded_post_cutoff=evidence_result.excluded_post_cutoff,
        )
    except (ValueError, KeyError, TypeError):
        return _failed(prediction.prediction_id, "validation_failed")
    return validated


def run_analyze(
    prediction_id: str,
    dry_run: bool = False,
    input_path: Path | None = None,
    payload: dict | None = None,
) -> AnalyzeResult:
    if not dry_run:
        raise RuntimeError("Persistent analyze is not implemented in this slice; use --dry-run")
    if payload is None:
        if input_path is None:
            raise ValueError("dry-run requires a fixture or in-memory prediction input")
        payload = load_prediction_payload(input_path)

    output = explain_prediction(payload, prediction_id=prediction_id, dry_run=True)
    return AnalyzeResult(
        prediction_id=output.prediction_id,
        dry_run=True,
        status=output.status,
        output=output,
    )
