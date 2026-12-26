import itertools

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from boatrace_agent.repositories.read_prediction import read_prediction


def test_replay_is_explicit_and_rejects_late_evidence():
    with Session(create_engine("sqlite://")) as db:
        sql = db.connection().exec_driver_sql
        sql(
            "create table prediction_sets(prediction_id,race_id,prediction_at_utc,missing,fetch_ids,mode,published_at_utc,closed_at_utc)"
        )
        sql(
            "insert into prediction_sets values('p',1,'2025-01-01','[]','[1]','replay',NULL,'2025-01-02')"
        )
        sql(
            "create table trifecta_predictions(prediction_id,first_entry,second_entry,third_entry,probability)"
        )
        sql(
            "create table prediction_evidence(prediction_id,evidence_id,metric,entry_number,value,unit,source_table,fetch_id,available_at_utc)"
        )
        assert read_prediction(db, "p") is None
        with pytest.raises(ValueError):
            read_prediction(db, "p", replay=True)
        sql(
            "insert into trifecta_predictions values('p',?,?,?,?)",
            [(*c, 1 / 120) for c in itertools.permutations(range(1, 7), 3)],
        )
        assert len(read_prediction(db, "p", replay=True).combinations) == 120
        sql("update prediction_sets set mode='live',published_at_utc='2025-01-01'")
        sql(
            "insert into prediction_evidence values('p','1','rank_number',1,'2',NULL,'entry_programs',1,'2025-01-01')"
        )
        assert read_prediction(db, "p").evidence[0].value == 2
        sql("update prediction_evidence set available_at_utc='2025-01-02'")
        with pytest.raises(ValueError):
            read_prediction(db, "p")
