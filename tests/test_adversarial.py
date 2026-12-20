import json
import sqlite3
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from ueos.algorithms import Optimizer, select_nsga
from ueos.api import create_app
from ueos.contracts import Algorithm, Evaluation
from ueos.engine import Engine
from ueos.evaluators import template


def test_nsga_tournament_prefers_crowding_boundary():
    p = template("convex")
    p.algorithm = Algorithm(name="nsga2", population=4)
    opt = Optimizer(p)
    opt.population = [
        Evaluation(
            id=i,
            candidate={"x1": i / 3},
            objectives={"f1": i, "f2": 3 - i},
            normalized=[i, 3 - i],
            feasible=True,
        )
        for i in range(4)
    ]
    # Among same-rank pairs containing an endpoint, the endpoint must beat an interior point.
    for _ in range(30):
        state = opt.rng.bit_generator.state
        a, b = opt.rng.choice(4, 2, replace=False)
        opt.rng.bit_generator.state = state
        chosen = opt._tournament()
        if (a in (0, 3)) != (b in (0, 3)):
            assert chosen.id in (0, 3)


def test_checkpoint_rejects_inconsistent_population():
    p = template("sphere")
    o = Optimizer(p)
    state = o.checkpoint()
    state["count"] = 8
    with pytest.raises(ValueError):
        Optimizer(p, state)


def test_database_single_owner(tmp_path):
    path = tmp_path / "owner.sqlite"
    e = Engine(path)
    try:
        with pytest.raises(ValueError, match="already owned"):
            Engine(path)
    finally:
        e.close()
    other = Engine(path)
    other.close()


def test_future_schema(tmp_path):
    path = tmp_path / "future.sqlite"
    con = sqlite3.connect(path)
    con.execute("PRAGMA user_version=99")
    con.close()
    with pytest.raises(ValueError):
        Engine(path)


def test_chunked_request_limit(tmp_path):
    with TestClient(create_app(tmp_path / "api.sqlite")) as c:
        assert c.post("/api/studies", content=iter([b"x" * 524288] * 3)).status_code == 413


def test_cli_and_sdk_export(tmp_path):
    path = tmp_path / "cli.sqlite"
    p = template("quadratic")
    p.algorithm = Algorithm(name="slsqp")
    p.budget = 40
    file = tmp_path / "problem.json"
    file.write_text(p.model_dump_json())

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "ueos.cli", "--db", str(path), *args], capture_output=True, text=True
        )

    assert cli("doctor").returncode == 0
    result = cli("studies", "create", str(file))
    assert result.returncode == 0, result.stderr
    sid = json.loads(result.stdout)["id"]
    assert cli("studies", "run", sid).returncode == 0
    result = cli("studies", "export", sid)
    assert json.loads(result.stdout)["evaluations"]
    bad = cli("problems", "validate", str(tmp_path / "missing.json"))
    assert bad.returncode == 2


def test_nsga_constraint_dominance():
    a = Evaluation(
        id=0, candidate={}, objectives={"f1": 100, "f2": 100}, normalized=[100, 100], feasible=True
    )
    b = Evaluation(
        id=1, candidate={}, objectives={"f1": 0, "f2": 0}, normalized=[0, 0], feasible=False, violation=0.1
    )
    c = b.model_copy(update={"id": 2, "violation": 0.2})
    assert [e.id for e in select_nsga([c, b, a], 2)] == [0, 1]
