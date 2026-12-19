"""Job orchestration for analyzing a prediction or processing pending predictions."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AnalyzeResult:
    prediction_id: str
    dry_run: bool
    status: str


def run_analyze(prediction_id: str, dry_run: bool = False) -> AnalyzeResult:
    return AnalyzeResult(
        prediction_id=prediction_id,
        dry_run=dry_run,
        status="pending",
    )


def run_process_pending(limit: int = 10, dry_run: bool = False) -> list[AnalyzeResult]:
    _ = (limit, dry_run)
    return []
