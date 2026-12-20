from math import isclose

from boatrace_agent.schemas.inputs import PredictionSetInput
from boatrace_agent.services.ranking import (
    rank_combinations,
    top_tied_candidates,
    win_probabilities,
)
from tests.fixtures.synthetic import tied_prediction, valid_prediction


def test_rank_by_probability_then_boat_lexicographic_order() -> None:
    prediction = PredictionSetInput.model_validate(tied_prediction())
    ranked = rank_combinations(prediction.combinations)
    tied = top_tied_candidates(ranked)
    assert [item.combination for item in tied] == [(1, 2, 3), (1, 3, 2)]
    assert ranked[0].probability == ranked[1].probability
    assert ranked[0].combination < ranked[1].combination


def test_win_probabilities_sum_twenty_combinations_and_equal_one() -> None:
    prediction = PredictionSetInput.model_validate(valid_prediction())
    wins = win_probabilities(prediction.combinations)
    for boat in range(1, 7):
        expected = sum(
            item.probability for item in prediction.combinations if item.combination[0] == boat
        )
        assert isclose(wins[boat], expected, rel_tol=0.0, abs_tol=1e-12)
        assert sum(1 for item in prediction.combinations if item.combination[0] == boat) == 20
    assert isclose(sum(wins.values()), 1.0, rel_tol=0.0, abs_tol=1e-12)


def test_internal_probabilities_are_not_rounded() -> None:
    prediction = PredictionSetInput.model_validate(valid_prediction())
    original = prediction.combinations[0].probability
    ranked = rank_combinations(prediction.combinations)
    matched = next(
        item for item in ranked if item.combination == prediction.combinations[0].combination
    )
    assert matched.probability == original
