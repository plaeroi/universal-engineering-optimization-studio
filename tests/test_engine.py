import json
import sqlite3
import time

import pytest

from ueos.contracts import Algorithm
from ueos.engine import Engine
from ueos.evaluators import REGISTRY, register, template


def test_run_persist_export(tmp_path):
    db = tmp_path / "study.sqlite"
    engine = Engine(db)
    p = template("sphere")
    p.budget = 11
    sid = engine.create(p)["id"]
    engine.run(sid)
    s = engine.get(sid)
    assert s["state"] == "COMPLETED" and s["calls"] == 11
    assert len(engine.evaluations(sid)) == 11
    data = json.loads(engine.export(sid, "json"))
    assert data["schema_version"] == "1.0"
    assert data["provenance"]["python"]
    engine.close()
    other = Engine(db)
    assert other.get(sid)["state"] == "COMPLETED"
    assert len(other.evaluations(sid)) == 11
    other.close()


def test_pause_resume_exact_stream(tmp_path):
    def slow(x, c, m):
        time.sleep(0.005)
        return {"f1": float(x["x1"]) ** 2 + float(x["x2"]) ** 2}, {}, {}

    name = "slow_engine"
    if name not in REGISTRY:
        register(name, slow, lambda: template("sphere"), "test evaluator")
    p = template("sphere")
    p.evaluator = name
    p.budget = 40
    p.algorithm = Algorithm(name="ga", population=8)
    e = Engine(tmp_path / "a.sqlite")
    sid = e.create(p)["id"]
    e.start(sid)
    deadline = time.monotonic() + 5
    while e.get(sid)["calls"] < 5 and time.monotonic() < deadline:
        time.sleep(0.005)
    e.control(sid, "pause")
    e.wait(sid)
    assert e.get(sid)["state"] == "PAUSED"
    assert 5 <= e.get(sid)["calls"] < 40
    e.run(sid)
    a = [r.candidate for r in e.evaluations(sid)]
    other = e.create(p)["id"]
    e.run(other)
    assert a == [r.candidate for r in e.evaluations(other)]
    e.close()


def test_cancel_idempotent(tmp_path):
    e = Engine(tmp_path / "s.sqlite")
    sid = e.create(template("sphere"))["id"]
    e.control(sid, "cancel")
    e.control(sid, "cancel")
    assert e.get(sid)["state"] == "CANCELLED"
    with pytest.raises(ValueError):
        e.run(sid)
    assert e.evaluations(sid) == []
    e.close()


def test_failed_evaluator_is_recorded_and_budgeted(tmp_path):
    def bad(x, c, m):
        return {"f1": float("nan")}, {}, {}

    if "bad_engine" not in REGISTRY:
        register("bad_engine", bad, lambda: template("sphere"), "bad test")
    p = template("sphere")
    p.evaluator = "bad_engine"
    p.budget = 5
    e = Engine(tmp_path / "s.sqlite")
    sid = e.create(p)["id"]
    e.run(sid)
    assert e.get(sid)["state"] == "FAILED"
    assert e.get(sid)["calls"] == 1
    assert e.evaluations(sid)[0].status == "FAILED"
    e.close()


def test_robust_calls_budget(tmp_path):
    from ueos.contracts import Robust, Uncertainty

    p = template("beam")
    p.budget = 17
    p.robust = Robust(
        parameters=[Uncertainty(id="load", distribution="uniform", low=900, high=1100)], samples=4
    )
    e = Engine(tmp_path / "s.sqlite")
    sid = e.create(p)["id"]
    e.run(sid)
    assert e.get(sid)["calls"] == 16
    assert len(e.evaluations(sid)) == 4
    assert all(r.calls == 4 for r in e.evaluations(sid))
    e.close()


def test_corrupt_or_future_database(tmp_path):
    path = tmp_path / "bad.sqlite"
    path.write_bytes(b"not sqlite")
    with pytest.raises(sqlite3.DatabaseError):
        Engine(path)
