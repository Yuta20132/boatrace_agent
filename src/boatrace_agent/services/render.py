"""Deterministic text rendering from verified numbers and selected IDs."""

from boatrace_agent.schemas.inputs import EvidenceItem, TrifectaCandidate
from boatrace_agent.schemas.outputs import AnalysisPayload, ObservationItem
from boatrace_agent.services.evidence import exhibition_times
from boatrace_agent.services.selection import SelectionResult

LIMITATION_TEXT = {
    "missing_original_exhibitions": "独自展示は基準時刻までに確認できませんでした。",
    "incomplete_exhibition": "展示タイムが6艇分揃っていないため、全艇の順位は断定できません。",
    "post_cutoff_excluded": "締切後に確定する情報は解説に使用していません。",
}


def format_combination(combination: tuple[int, int, int]) -> str:
    return f"{combination[0]}-{combination[1]}-{combination[2]}"


def format_probability_percent(probability: float) -> str:
    """Round to 1 decimal percent at display time only."""
    return f"{probability * 100:.1f}"


def format_seconds(value: float | str) -> str:
    """Display exhibition times to hundredths of a second; internal values stay unrounded."""
    return f"{float(value):.2f}"


def format_difference_seconds(difference: float) -> str:
    """Round derived differences to 2 decimal places at display time only."""
    return f"{difference:.2f}"


def _join_boats(boats: list[int]) -> str:
    labels = [f"{boat}号艇" for boat in boats]
    if len(labels) == 1:
        return labels[0]
    if len(labels) == 2:
        return f"{labels[0]}と{labels[1]}"
    return "、".join(labels[:-1]) + f"、および{labels[-1]}"


def _join_combinations(candidates: list[TrifectaCandidate]) -> str:
    labels = [format_combination(item.combination) for item in candidates]
    if len(labels) == 1:
        return labels[0]
    if len(labels) == 2:
        return f"{labels[0]}と{labels[1]}"
    return "、".join(labels[:-1]) + f"、および{labels[-1]}"


def render_summary(top_tied: list[TrifectaCandidate]) -> str:
    percent = format_probability_percent(top_tied[0].probability)
    names = _join_combinations(top_tied)
    if len(top_tied) == 1:
        return f"3連単の予測確率は{names}が最も高く、{percent}%です。"
    return f"3連単の予測確率は{names}が同率で最も高く、{percent}%です。"


def render_exhibition_observations(evidence: list[EvidenceItem]) -> list[ObservationItem]:
    times = exhibition_times(evidence)
    observations: list[ObservationItem] = []
    for boat in sorted(times):
        item = times[boat]
        observations.append(
            ObservationItem(
                text=f"{boat}号艇の通常展示タイムは{format_seconds(item.value)}秒です。",
                evidence_ids=[item.evidence_id],
            )
        )

    present = len(times)
    if present == 6:
        numeric = {boat: float(item.value) for boat, item in times.items()}
        fastest = min(numeric.values())
        fastest_boats = [boat for boat in sorted(numeric) if numeric[boat] == fastest]
        mean = sum(numeric.values()) / 6.0
        difference = mean - fastest
        fastest_ids = [times[boat].evidence_id for boat in fastest_boats]
        time_text = format_seconds(fastest)
        boats_text = _join_boats(fastest_boats)
        if len(fastest_boats) == 1:
            observations.append(
                ObservationItem(
                    text=f"展示タイムが最も速いのは{boats_text}で、{time_text}秒です。",
                    evidence_ids=fastest_ids,
                )
            )
        else:
            observations.append(
                ObservationItem(
                    text=f"展示タイムが最も速いのは{boats_text}で、同率の{time_text}秒です。",
                    evidence_ids=fastest_ids,
                )
            )
        observations.append(
            ObservationItem(
                text=(
                    f"最速タイムは6艇平均より{format_difference_seconds(difference)}秒速いです。"
                ),
                evidence_ids=[times[boat].evidence_id for boat in sorted(times)],
            )
        )
    else:
        observations.append(
            ObservationItem(
                text=f"展示タイムは{present}艇分のみ確認できました。",
                evidence_ids=[times[boat].evidence_id for boat in sorted(times)],
            )
        )
    return observations


def render_limitations(limitation_codes: list[str], exhibition_count: int) -> list[str]:
    texts: list[str] = []
    for code in limitation_codes:
        if code == "incomplete_exhibition":
            texts.append(
                f"展示タイムは{exhibition_count}艇分のみ確認できたため、全艇の順位は断定できません。"
            )
            continue
        if code in LIMITATION_TEXT:
            texts.append(LIMITATION_TEXT[code])
            continue
        if code == "missing_exhibition_times":
            continue
        if code.startswith("missing_"):
            notice = "一部の特徴量に欠損があります。内側・外側の比較対象がない場合も含みます。"
            if notice not in texts:
                texts.append(notice)
    return texts


def render_payload(selection: SelectionResult) -> AnalysisPayload:
    observations = render_exhibition_observations(selection.exhibition_evidence)
    return AnalysisPayload(
        summary=render_summary(selection.top_tied),
        observations=observations,
        limitations=render_limitations(
            selection.limitation_codes,
            exhibition_count=len(exhibition_times(selection.exhibition_evidence)),
        ),
    )
