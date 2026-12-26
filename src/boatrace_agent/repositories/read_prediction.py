"""Read predictor data without creating analysis records."""

import json
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from boatrace_agent.schemas.inputs import EvidenceItem, PredictionSetInput, TrifectaCandidate


def read_prediction(
    session: Session, prediction_id: str, *, replay: bool = False
) -> PredictionSetInput | None:
    params = {
        "pid": prediction_id,
        "mode": "replay" if replay else "live",
        "now": datetime.now(UTC).replace(tzinfo=None),
    }
    parent = (
        session.execute(
            text("""SELECT prediction_id,race_id,prediction_at_utc,missing,fetch_ids
        FROM prediction_sets WHERE prediction_id=:pid AND mode=:mode
          AND ((mode='live' AND published_at_utc<=:now AND published_at_utc<closed_at_utc)
            OR (mode='replay' AND published_at_utc IS NULL))"""),
            params,
        )
        .mappings()
        .one_or_none()
    )
    if parent is None:
        return None
    cutoff = datetime.fromisoformat(str(parent["prediction_at_utc"])).replace(tzinfo=UTC)
    combos = [
        TrifectaCandidate(combination=(a, b, c), probability=p)
        for a, b, c, p in session.execute(
            text("""SELECT first_entry,second_entry,third_entry,probability
            FROM trifecta_predictions WHERE prediction_id=:pid
            ORDER BY probability DESC,first_entry,second_entry,third_entry"""),
            params,
        )
    ]
    evidence = []
    ids = set(json.loads(parent["fetch_ids"]))
    for row in session.execute(
        text("""SELECT evidence_id,metric,entry_number,value,unit,
        source_table,fetch_id,available_at_utc FROM prediction_evidence
        WHERE prediction_id=:pid ORDER BY evidence_id"""),
        params,
    ).mappings():
        item = dict(row)
        when = datetime.fromisoformat(str(item["available_at_utc"])).replace(tzinfo=UTC)
        if (
            when > cutoff
            or item["fetch_id"] not in ids
            or item["source_table"] not in {"entry_programs", "entry_previews", "race_weather"}
        ):
            raise ValueError("Unverified prediction evidence")
        item.update(
            available_at_utc=when, fetch_id=str(item["fetch_id"]), value=json.loads(item["value"])
        )
        evidence.append(EvidenceItem(**item))
    return PredictionSetInput(
        prediction_id=prediction_id,
        race_id=str(parent["race_id"]),
        prediction_at_utc=cutoff,
        combinations=combos,
        evidence=evidence,
        missing=json.loads(parent["missing"]),
    )
