import time

from ueos.algorithms import Optimizer
from ueos.contracts import Evaluation
from ueos.engine import Engine
from ueos.evaluators import REGISTRY, register, template


def test_restart_recovers_reserved_evaluation_without_repeating(tmp_path):
    p = template("sphere")
    p.budget = 4
    e = Engine(tmp_path / "recover.sqlite")
    sid = e.create(p)["id"]
    opt = Optimizer(p)
    x = opt.ask()
    e.reserve(
        sid, Evaluation(id=0, candidate=x, status="FAILED", error="interrupted evaluation"), opt.checkpoint()
    )
    with e.store.transaction() as db:
        db.execute("UPDATE studies SET state='RUNNING' WHERE id=?", (sid,))
    e.close()
    other = Engine(tmp_path / "recover.sqlite")
    assert other.get(sid)["state"] == "PAUSED"
    assert other.get(sid)["calls"] == 1
    other.run(sid)
    es = other.evaluations(sid)
    assert len(es) == 4 and es[0].status == "FAILED"
    assert all(r.status == "OK" for r in es[1:])
    assert other.get(sid)["calls"] == 4
    other.close()


def test_active_cancellation_preserves_partial_results(tmp_path):
    def slow(x, c, m):
        time.sleep(0.01)
        return {"f1": float(x["x1"]) ** 2 + float(x["x2"]) ** 2}, {}, {}

    if "cancel_slow" not in REGISTRY:
        register("cancel_slow", slow, lambda: template("sphere"), "test")
    p = template("sphere")
    p.evaluator = "cancel_slow"
    p.budget = 100
    e = Engine(tmp_path / "cancel.sqlite")
    sid = e.create(p)["id"]
    e.start(sid)
    deadline = time.monotonic() + 5
    while e.get(sid)["calls"] < 3 and time.monotonic() < deadline:
        time.sleep(0.005)
    e.control(sid, "cancel")
    e.wait(sid)
    assert e.get(sid)["state"] == "CANCELLED"
    n = e.get(sid)["calls"]
    time.sleep(0.03)
    assert 3 <= n < 100 and e.get(sid)["calls"] == n
    assert len(e.evaluations(sid)) == n
    e.close()


def test_checkpoint_evaluator_version_mismatch(tmp_path):
    e = Engine(tmp_path / "v.sqlite")
    p = template("sphere")
    sid = e.create(p)["id"]
    o = Optimizer(p)
    x = o.ask()
    r = Evaluation(id=0, candidate=x, status="FAILED", error="interrupted evaluation")
    e.reserve(sid, r, {**o.checkpoint(), "evaluator_version": "future"})
    with e.store.transaction() as db:
        db.execute("UPDATE studies SET state='PAUSED' WHERE id=?", (sid,))
    e.run(sid)
    assert e.get(sid)["state"] == "FAILED"
    assert "version" in e.get(sid)["reason"]
    e.close()
