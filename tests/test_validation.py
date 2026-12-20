import itertools
import math

import pytest

from ueos.analysis import dominates, hypervolume, pareto
from ueos.contracts import Evaluation
from ueos.evaluators import evaluate, template, validate_problem


@pytest.mark.parametrize("model", ["beam", "wing", "thermal", "electrical"])
def test_registered_models_reject_false_units(model):
    p = template(model)
    p.variables[0].unit = "mm"
    with pytest.raises(ValueError, match="unit"):
        validate_problem(p)


@pytest.mark.parametrize(
    "model",
    [
        "sphere",
        "rosenbrock",
        "rastrigin",
        "ackley",
        "quadratic",
        "convex",
        "zdt1",
        "zdt2",
        "zdt3",
        "beam",
        "wing",
        "thermal",
        "electrical",
    ],
)
def test_valid_template_outputs_and_constraints(model):
    p = template(model)
    validate_problem(p)
    e = evaluate(p, {v.id: v.initial for v in p.variables}, 0)
    assert e.status == "OK" and math.isfinite(e.violation)
    assert e.feasible == (e.violation == 0)


def test_dominance_transitivity_exhaustive_grid():
    pts = list(itertools.product(range(3), repeat=2))
    for a, b, c in itertools.product(pts, repeat=3):
        if dominates(list(a), list(b)) and dominates(list(b), list(c)):
            assert dominates(list(a), list(c))


def test_duplicate_and_tied_front_sweep():
    points = [[1, 3], [1, 3], [2, 3], [2, 2], [3, 2], [3, 4]]
    es = [
        Evaluation(id=i, candidate={}, objectives={"a": p[0], "b": p[1]}, normalized=p, feasible=True)
        for i, p in enumerate(points)
    ]
    assert [e.id for e in pareto(es)] == [0, 1, 3]
    assert hypervolume([e.normalized for e in pareto(es)], [4, 4]) == 5


def test_evaluator_nonfinite_diagnostics_recorded(monkeypatch):
    from ueos.evaluators import REGISTRY

    monkeypatch.setattr(
        REGISTRY["sphere"], "function", lambda x, c, m: ({"f1": 0}, {}, {"bad": float("nan")})
    )
    r = evaluate(template("sphere"), {"x1": 0, "x2": 0}, 0)
    assert r.status == "FAILED" and not r.feasible
