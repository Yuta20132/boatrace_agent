from datetime import datetime

from pydantic import BaseModel, Field


class TrifectaCandidate(BaseModel):
    combination: tuple[int, int, int]
    probability: float = Field(ge=0.0, le=1.0)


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
    prediction_id: str
    race_id: str
    prediction_at_utc: datetime
    top: list[TrifectaCandidate] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
