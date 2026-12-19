"""Read-only repository for predictor tables (prediction_sets, trifecta_predictions, prediction_evidence)."""

from sqlalchemy.orm import Session


class PredictionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_pending_prediction_ids(self, version_key: str, limit: int = 10) -> list[str]:
        raise NotImplementedError("Phase 3: implement DB query for pending predictions")
