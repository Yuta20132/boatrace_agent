"""Read-only repository for predictor tables (prediction_sets, trifecta_predictions, prediction_evidence)."""

from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session


class PredictionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_pending_prediction_ids(
        self, version_key: str, limit: int = 10, *, replay=False
    ) -> list[str]:
        if not 1 <= limit <= 100:
            raise ValueError("Invalid batch size")
        return list(
            self._session.scalars(
                text("""
            SELECT p.prediction_id FROM prediction_sets p
            JOIN paper_decisions d ON d.prediction_id=p.prediction_id
            LEFT JOIN race_analyses a ON a.prediction_id=p.prediction_id AND a.version_key=:version
            WHERE p.mode=:mode AND p.run_id LIKE 'omura-%'
              AND ((p.mode='live' AND p.published_at_utc<=:now AND p.published_at_utc<p.closed_at_utc)
                OR (p.mode='replay' AND p.published_at_utc IS NULL))
              AND (a.analysis_id IS NULL OR (a.status='running' AND a.lease_until_utc<=:now))
            ORDER BY p.prediction_at_utc DESC,p.prediction_id LIMIT :limit
        """),
                {
                    "version": version_key,
                    "mode": "replay" if replay else "live",
                    "now": datetime.now(UTC).replace(tzinfo=None),
                    "limit": limit,
                },
            )
        )
