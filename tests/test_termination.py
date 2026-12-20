import time

from ueos.algorithms import Optimizer
from ueos.contracts import Algorithm
from ueos.engine import Engine
from ueos.evaluators import REGISTRY, evaluate, register, template


def test_time_budget_records_reason_and_partial_results(tmp_path):
    def slow(x, c, m):
        time.sleep(0.01)
        return {"f1": 1.0}, {}, {}

    if "timed_evaluation" not in REGISTRY:
        register("timed_evaluation", slow, lambda: template("sphere"), "timed test")
    p = template("sphere")
    p.evaluator = "timed_evaluation"
    p.budget = 100
    p.termination.seconds = 0.04
    e = Engine(tmp_path / "time.sqlite")
    sid = e.create(p)["id"]
    e.run(sid)
    s = e.get(sid)
    assert s["state"] == "COMPLETED" and s["reason"] == "time_budget"
    assert 1 <= s["calls"] < 100
    e.close()


def test_stagnation_is_distinct_from_budget():
    p = template("sphere")
    p.algorithm = Algorithm(name="de", population=4)
    p.budget = 100
    p.termination.stagnation = 2
    for v in p.variables:
        v.lower = 0
        v.upper = 0
        v.initial = 0
    o = Optimizer(p)
    while (x := o.ask()) is not None:
        o.tell(evaluate(p, x, o.count))
    assert o.reason == "stagnation_tolerance" and o.count < 100


def test_cooperative_timeout_records_failure(tmp_path):
    def slow(x, c, m):
        time.sleep(0.02)
        return {"f1": 1.0}, {}, {}

    if "timeout_evaluation" not in REGISTRY:
        register("timeout_evaluation", slow, lambda: template("sphere"), "timeout test")
    p = template("sphere")
    p.evaluator = "timeout_evaluation"
    p.termination.evaluation_timeout = 0.001
    e = Engine(tmp_path / "timeout.sqlite")
    sid = e.create(p)["id"]
    e.run(sid)
    assert e.get(sid)["state"] == "FAILED" and e.get(sid)["calls"] == 1
    assert e.evaluations(sid)[0].status == "TIMEOUT"
    e.close()
