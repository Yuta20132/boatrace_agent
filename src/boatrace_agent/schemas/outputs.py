from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

AnalysisStatus = Literal["pending", "running", "ready", "fallback", "failed"]


class ObservationItem(BaseModel):
    text: str
    evidence_ids: list[str] = Field(default_factory=list)


class AnalysisPayload(BaseModel):
    summary: str
    observations: list[ObservationItem] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class RaceAnalysisOutput(BaseModel):
    analysis_id: str
    prediction_id: str
    status: AnalysisStatus
    published_at_utc: datetime | None = None
    payload: AnalysisPayload | None = None
    error_code: str | None = None
