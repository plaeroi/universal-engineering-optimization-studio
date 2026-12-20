import threading

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from ueos.api import create_app
from ueos.contracts import Problem, Robust, Uncertainty
from ueos.engine import Engine
from ueos.evaluators import REGISTRY, register, template


def test_robust_gradient_algorithms_rejected():
    raw = template("beam").model_dump()
    raw["objectives"] = raw["objectives"][:1]
    raw["algorithm"]["name"] = "slsqp"
    raw["robust"] = {"parameters": [{"id": "load", "distribution": "uniform", "low": 900, "high": 1100}]}
    with pytest.raises(ValidationError, match="robust"):
        Problem.model_validate(raw)


def test_robust_cancel_checks_each_sample_boundary(tmp_path):
    calls = []
    entered = threading.Event()
    release = threading.Event()

    def slow(x, c, m):
        calls.append(c)
        entered.set()
        release.wait(3)
        return {"f1": 1.0}, {}, {}

    if "robust_cancel" not in REGISTRY:
        register("robust_cancel", slow, lambda: template("sphere"), "test", ("load",))
    p = template("sphere")
    p.evaluator = "robust_cancel"
    p.budget = 100
    p.robust = Robust(parameters=[Uncertainty(id="load", distribution="uniform", low=1, high=2)], samples=20)
    e = Engine(tmp_path / "s.sqlite")
    sid = e.create(p)["id"]
    e.start(sid)
    assert entered.wait(3)
    e.control(sid, "cancel")
    release.set()
    e.wait(sid)
    assert e.get(sid)["state"] == "CANCELLED"
    assert len(calls) == 1 and e.get(sid)["calls"] == 1
    assert e.evaluations(sid)[0].status == "FAILED"
    e.close()


def test_close_queued_study_without_illegal_transition(tmp_path):
    e = Engine(tmp_path / "queued.sqlite")
    sid = e.create(template("sphere"))["id"]
    with e.guard:
        e.start(sid)
        assert e.get(sid)["state"] == "QUEUED"
        e.control(sid, "pause")
    e.close()


def test_custom_local_port_same_origin(tmp_path):
    with TestClient(create_app(tmp_path / "p.sqlite", port=9000), base_url="http://127.0.0.1:9000") as c:
        assert (
            c.post(
                "/api/problems/validate",
                json=template("sphere").model_dump(),
                headers={"Origin": "http://127.0.0.1:9000"},
            ).status_code
            == 200
        )
        assert (
            c.post(
                "/api/problems/validate",
                json=template("sphere").model_dump(),
                headers={"Origin": "http://127.0.0.1:9999"},
            ).status_code
            == 403
        )
