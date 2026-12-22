"""Ranking and probability aggregation for 120 trifecta combinations."""

from boatrace_agent.schemas.inputs import PredictionSetInput, TrifectaCandidate


def rank_combinations(combinations: list[TrifectaCandidate]) -> list[TrifectaCandidate]:
    """Sort by probability descending; ties break by boat-number lexicographic order."""
    return sorted(combinations, key=lambda item: (-item.probability, item.combination))


def win_probabilities(combinations: list[TrifectaCandidate]) -> dict[int, float]:
    """Each boat's win probability is the sum of the 20 combinations where it finishes first."""
    totals = {boat: 0.0 for boat in range(1, 7)}
    for candidate in combinations:
        totals[candidate.combination[0]] += candidate.probability
    return totals


def top_tied_candidates(ranked: list[TrifectaCandidate]) -> list[TrifectaCandidate]:
    if not ranked:
        return []
    top_probability = ranked[0].probability
    tied: list[TrifectaCandidate] = []
    for candidate in ranked:
        if candidate.probability != top_probability:
            break
        tied.append(candidate)
    return tied


def summarize_prediction(prediction: PredictionSetInput, top_k: int = 5) -> dict[str, object]:
    ranked = rank_combinations(prediction.combinations)
    return {
        "ranked": ranked,
        "top": ranked[:top_k],
        "top_tied": top_tied_candidates(ranked),
        "win_probabilities": win_probabilities(prediction.combinations),
    }
