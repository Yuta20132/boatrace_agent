"""Claim one prediction per transaction and publish only validated explanations."""

import hashlib
import json
import logging
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from boatrace_agent.config import get_settings, load_yaml_config
from boatrace_agent.jobs.analyze import explain_prediction
from boatrace_agent.repositories.analyses import RaceAnalysisModel as Analysis
from boatrace_agent.repositories.predictions import PredictionRepository
from boatrace_agent.repositories.read_prediction import read_prediction
from boatrace_agent.services.context import paper_summary

log = logging.getLogger(__name__)
PULSE = Path("/tmp/agent-heartbeat")


def now():
    return datetime.now(UTC).replace(tzinfo=None)


def version():
    config = load_yaml_config()
    return (
        "rules-"
        + hashlib.sha256(
            json.dumps([config["version"], config["prediction"], "no-llm"], sort_keys=True).encode()
        ).hexdigest()
    )


def claim(engine, pid, key):
    token = uuid4().hex
    at = now()
    lease = at + timedelta(seconds=load_yaml_config()["worker"]["lease_seconds"])
    aid = hashlib.sha256(f"{pid}/{key}".encode()).hexdigest()
    fields = {
        "status": "running",
        "worker_token": token,
        "lease_until_utc": lease,
        "updated_at_utc": at,
    }
    try:
        with Session(engine) as db, db.begin():
            if db.get(Analysis, aid) is None:
                db.add(
                    Analysis(
                        analysis_id=aid, prediction_id=pid, version_key=key, attempts=1, **fields
                    )
                )
            else:
                changed = db.execute(
                    update(Analysis)
                    .where(
                        Analysis.analysis_id == aid,
                        Analysis.status == "running",
                        Analysis.lease_until_utc <= at,
                    )
                    .values(attempts=Analysis.attempts + 1, **fields)
                )
                if not changed.rowcount:
                    return None
    except IntegrityError:
        with Session(engine) as db:
            if db.get(Analysis, aid) is None:
                raise
        return None
    return aid, token


def finish(engine, owner, replay, payload, error):
    aid, token = owner
    at = now()
    with Session(engine) as db, db.begin():
        changed = db.execute(
            update(Analysis)
            .where(
                Analysis.analysis_id == aid,
                Analysis.status == "running",
                Analysis.worker_token == token,
                Analysis.lease_until_utc > at,
            )
            .values(
                status="failed" if error else "ready",
                error_code=error,
                payload=None if error else payload,
                updated_at_utc=at,
                worker_token=None,
                lease_until_utc=None,
                published_at_utc=None if replay else at,
            )
        )
        if not changed.rowcount:
            raise RuntimeError("lease expired")


def generate(db, pid, replay):
    prediction = read_prediction(db, pid, replay=replay)
    if prediction is None:
        raise ValueError("prediction unavailable")
    output = explain_prediction(prediction.model_dump(mode="json"), prediction_id=pid)
    if output.status != "ready" or output.payload is None:
        raise ValueError("invalid analysis")
    family, models, decision = db.execute(
        text("""SELECT family,model_probabilities,decision
        FROM paper_decisions WHERE prediction_id=:id"""),
        {"id": pid},
    ).one()
    explanation = paper_summary(prediction, family, json.loads(models), json.loads(decision))
    ranking = sorted(prediction.combinations, key=lambda c: -c.probability)
    second = ""
    if ranking[0].probability > ranking[1].probability > ranking[2].probability:
        combo = "-".join(map(str, ranking[1].combination))
        second = f"次点は{combo}の{ranking[1].probability:.1%}です。"
    output.payload.summary = (
        "8モデルの平均では、" + output.payload.summary + second + " " + explanation
    )
    return output.payload.model_dump(mode="json")


def process(engine, limit=10, *, replay=False, dry_run=False):
    key = version()
    with Session(engine) as db:
        ids = PredictionRepository(db).list_pending_prediction_ids(key, limit, replay=replay)
    results = []
    for pid in ids:
        owner = None if dry_run else claim(engine, pid, key)
        if not dry_run and not owner:
            continue
        payload = error = None
        try:
            with Session(engine) as db:
                payload = generate(db, pid, replay)
        except (ValueError, KeyError, TypeError, ArithmeticError, AttributeError) as exc:
            log.error("invalid input %s (%s)", pid, type(exc).__name__)
            error = "invalid_prediction_or_decision"
        if owner:
            finish(engine, owner, replay, payload, error)
        results.append(
            {"prediction_id": pid, "status": "failed" if error else "ready", "error_code": error}
        )
    return results


def connect():
    return create_engine(get_settings().database_url, pool_pre_ping=True, hide_parameters=True)


def serve():
    logging.basicConfig(level=logging.INFO)
    engine = connect()
    while True:
        try:
            results = process(engine)
            if results:
                log.info("analysis batch %s", results)
            PULSE.touch()
        except SQLAlchemyError as exc:
            log.error("database error %s", type(exc).__name__)
        time.sleep(15)
