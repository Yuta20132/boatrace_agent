"""Deterministic rule-based (and optional LLM) selection of candidates and evidence."""

from dataclasses import dataclass, field

from boatrace_agent.schemas.inputs import EvidenceItem, TrifectaCandidate
from boatrace_agent.services.evidence import exhibition_times
from boatrace_agent.services.ranking import top_tied_candidates


@dataclass(frozen=True)
class SelectionResult:
    top_tied: list[TrifectaCandidate]
    selected_candidates: list[TrifectaCandidate]
    exhibition_evidence: list[EvidenceItem]
    limitation_codes: list[str] = field(default_factory=list)


def select_fixed_rules(
    ranked: list[TrifectaCandidate],
    accepted_evidence: list[EvidenceItem],
    missing: list[str],
    excluded_post_cutoff: list[EvidenceItem],
    top_k: int = 5,
) -> SelectionResult:
    times = exhibition_times(accepted_evidence)
    exhibition_evidence = [times[boat] for boat in sorted(times)]
    limitation_codes: list[str] = []

    if "original_exhibitions" in missing:
        limitation_codes.append("missing_original_exhibitions")

    if len(times) < 6:
        limitation_codes.append("incomplete_exhibition")

    if excluded_post_cutoff:
        limitation_codes.append("post_cutoff_excluded")

    extra_missing = [
        name
        for name in missing
        if name != "original_exhibitions" and f"missing_{name}" not in limitation_codes
    ]
    for name in extra_missing:
        limitation_codes.append(f"missing_{name}")

    return SelectionResult(
        top_tied=top_tied_candidates(ranked),
        selected_candidates=ranked[:top_k],
        exhibition_evidence=exhibition_evidence,
        limitation_codes=limitation_codes,
    )
