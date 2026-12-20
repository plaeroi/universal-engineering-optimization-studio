from ueos.contracts import Robust, Uncertainty
from ueos.engine import Engine
from ueos.evaluators import REGISTRY, register, template


def test_unwritable_database_does_not_leave_dead_worker_running(tmp_path):
    engine = Engine(tmp_path / "readonly.sqlite")

    def readonly(x, c, m):
        with engine.store.lock:
            engine.store.db.execute("PRAGMA query_only=ON")
        return {"f1": 1.0}, {}, {}

    if "readonly_evaluator" not in REGISTRY:
        register("readonly_evaluator", readonly, lambda: template("sphere"), "I/O failure test")
    p = template("sphere")
    p.evaluator = "readonly_evaluator"
    p.budget = 3
    sid = engine.create(p)["id"]
    engine.run(sid)
    try:
        state = engine.get(sid)
        assert state["state"] == "FAILED"
        assert "persistence" in state["reason"].lower()
        assert state["calls"] == 1
        assert engine.evaluations(sid)[0].status == "FAILED"
    finally:
        with engine.store.lock:
            engine.store.db.execute("PRAGMA query_only=OFF")
        engine.close()


def test_terminal_control_write_failure_uses_same_safe_fallback(tmp_path, monkeypatch):
    engine = Engine(tmp_path / "terminal.sqlite")

    def cancel(x, c, m):
        engine.control(sid, "cancel")
        return {"f1": 1.0}, {}, {}

    if "terminal_readonly" not in REGISTRY:
        register("terminal_readonly", cancel, lambda: template("sphere"), "test", ("load",))
    p = template("sphere")
    p.evaluator = "terminal_readonly"
    p.budget = 10
    p.robust = Robust(parameters=[Uncertainty(id="load", distribution="uniform", low=1, high=2)], samples=4)
    sid = engine.create(p)["id"]
    original = engine._record

    def make_readonly(*args):
        original(*args)
        with engine.store.lock:
            engine.store.db.execute("PRAGMA query_only=ON")

    monkeypatch.setattr(engine, "_record", make_readonly)
    engine.run(sid)
    try:
        state = engine.get(sid)
        assert state["state"] == "FAILED" and "persistence" in state["reason"].lower()
    finally:
        with engine.store.lock:
            engine.store.db.execute("PRAGMA query_only=OFF")
        engine.close()
