import json
from datetime import timedelta
from itertools import permutations

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from boatrace_agent.jobs import worker
from boatrace_agent.repositories.analyses import Base
from boatrace_agent.repositories.analyses import RaceAnalysisModel as Analysis


@pytest.fixture
def engine():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with engine.begin() as c:
        sql = c.exec_driver_sql
        sql("""CREATE TABLE prediction_sets(prediction_id,mode,run_id,race_id,prediction_at_utc,
               published_at_utc,closed_at_utc,fetch_ids,missing)""")
        sql("""CREATE TABLE paper_decisions(prediction_id,family,model_probabilities,decision)""")
        sql("""CREATE TABLE trifecta_predictions(prediction_id,first_entry,second_entry,
               third_entry,probability)""")
        sql("""CREATE TABLE prediction_evidence(prediction_id,evidence_id,metric,entry_number,
               value,unit,source_table,fetch_id,available_at_utc)""")
        sql("""INSERT INTO prediction_sets VALUES('pred','live','omura-fixed-mean8-v1-test',1,
             '2025-01-01','2025-01-01 00:00:05','2025-01-01 00:05:00','[1]','["1:inside_st_margin"]')""")
        d = {}
        for a, b, t in permutations(range(1, 7), 3):
            p = 0.13 if (a, b, t) == (1, 2, 3) else 0.87 / 119
            d[f"{a}-{b}-{t}"] = p
            sql("INSERT INTO trifecta_predictions VALUES('pred',?,?,?,?)", (a, b, t, p))
        decision = {
            "votes": 8,
            "ticket": "1-2-3",
            "band12": 8,
            "band10": 8,
            "a_class": 6,
            "gap": 0,
            "blocked": None,
            "matches": {"4-B": True, "4-C": True, "7-A": True},
            "decisions": {"4-B": "buy", "at_least_two": "buy"},
        }
        sql(
            "INSERT INTO paper_decisions VALUES('pred','fixed',?,?)",
            (json.dumps(dict.fromkeys(range(8), d)), json.dumps(decision)),
        )
        for lane in range(1, 7):
            for metric, value, unit, table in [
                ("exhibition_time_sec", 6.70 + lane / 100, "s", "entry_previews"),
                ("exhibition_course", lane, None, "entry_previews"),
                ("rank_number", 1, None, "entry_programs"),
                ("national_win_rate", 6.2, None, "entry_programs"),
                ("motor_top_2_percent", 35, "%", "entry_programs"),
                ("wind_direction_number", 9, None, "race_weather"),
                ("wind_speed_mps", 2, "m/s", "race_weather"),
            ]:
                sql(
                    "INSERT INTO prediction_evidence VALUES('pred',?,?,?,?,?,?,1,'2024-12-31')",
                    (f"{lane}-{metric}", metric, lane, json.dumps(value), unit, table),
                )
    return engine


def test_live_explanation_once(engine):
    assert worker.process(engine, dry_run=True)[0]["status"] == "ready"
    assert worker.process(engine)[0]["status"] == "ready"
    assert worker.process(engine) == []
    with Session(engine) as s:
        a = s.scalars(select(Analysis)).one()
        assert a.published_at_utc and a.attempts == 1
        assert "8モデル中8" in a.payload["summary"] and "4-B単独が購入" in a.payload["summary"]
        assert "inside_st_margin" not in str(a.payload)
        assert "モーター2連率35.0%" in str(a.payload) and "横風" in str(a.payload)


def test_replay_is_never_published(engine):
    with engine.begin() as c:
        c.exec_driver_sql("UPDATE prediction_sets SET mode='replay',published_at_utc=NULL")
    assert worker.process(engine) == []
    assert worker.process(engine, replay=True)[0]["status"] == "ready"
    with Session(engine) as s:
        assert s.scalars(select(Analysis)).one().published_at_utc is None


def test_wrong_decision_fails_closed(engine):
    with engine.begin() as c:
        c.exec_driver_sql("UPDATE paper_decisions SET decision='{}'")
    assert worker.process(engine)[0]["status"] == "failed"
    with Session(engine) as s:
        assert s.scalars(select(Analysis)).one().payload is None


def test_lease_recovery(engine, monkeypatch):
    first = worker.claim(engine, "pred", "v1")
    assert worker.claim(engine, "pred", "v1") is None
    later = worker.now() + timedelta(hours=1)
    monkeypatch.setattr(worker, "now", lambda: later)
    second = worker.claim(engine, "pred", "v1")
    assert first != second
    with pytest.raises(RuntimeError):
        worker.finish(engine, first, False, None, "error")
    worker.finish(engine, second, False, None, "error")
    assert worker.claim(engine, "pred", "v1") is None
