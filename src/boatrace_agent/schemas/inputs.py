from datetime import datetime
from math import isfinite

from pydantic import BaseModel, Field, field_validator, model_validator

BOAT_NUMBERS = frozenset(range(1, 7))
EXPECTED_COMBINATIONS = 120
PROBABILITY_SUM_TOLERANCE = 1.0e-6


def _as_boat_tuple(combination: tuple[int, int, int] | list[int]) -> tuple[int, int, int]:
    boats = tuple(combination)
    if len(boats) != 3:
        raise ValueError("combination must contain exactly 3 boat numbers")
    return boats  # type: ignore[return-value]


class TrifectaCandidate(BaseModel):
    combination: tuple[int, int, int]
    probability: float = Field(ge=0.0, le=1.0)

    @field_validator("combination")
    @classmethod
    def validate_combination(cls, value: tuple[int, int, int]) -> tuple[int, int, int]:
        boats = _as_boat_tuple(value)
        if any(boat not in BOAT_NUMBERS for boat in boats):
            raise ValueError("boat numbers must be integers from 1 to 6")
        if len(set(boats)) != 3:
            raise ValueError("combination boats must be distinct")
        return boats

    @field_validator("probability")
    @classmethod
    def validate_finite_probability(cls, value: float) -> float:
        if not isfinite(value):
            raise ValueError("probability must be a finite number")
        return value


class EvidenceItem(BaseModel):
    evidence_id: str
    metric: str
    entry_number: int = Field(ge=1, le=6)
    value: float | int | str
    unit: str | None = None
    source_table: str
    fetch_id: str
    available_at_utc: datetime


class PredictionInput(BaseModel):
    """Post-validation summary used after the 120 combinations have been checked."""

    prediction_id: str
    race_id: str
    prediction_at_utc: datetime
    top: list[TrifectaCandidate] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)


class PredictionSetInput(BaseModel):
    """Full prediction input: exactly 120 trifecta combinations plus evidence."""

    prediction_id: str
    race_id: str
    prediction_at_utc: datetime
    combinations: list[TrifectaCandidate]
    evidence: list[EvidenceItem] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_full_combination_set(self) -> "PredictionSetInput":
        if len(self.combinations) != EXPECTED_COMBINATIONS:
            raise ValueError(f"exactly {EXPECTED_COMBINATIONS} combinations are required")

        seen: set[tuple[int, int, int]] = set()
        total = 0.0
        for candidate in self.combinations:
            if candidate.combination in seen:
                raise ValueError("duplicate combinations are not allowed")
            seen.add(candidate.combination)
            total += candidate.probability

        if abs(total - 1.0) > PROBABILITY_SUM_TOLERANCE:
            raise ValueError("combination probabilities must sum to 1 ± 1e-6")
        return self
