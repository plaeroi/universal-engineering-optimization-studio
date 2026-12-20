import math

import pytest
from pydantic import ValidationError

from ueos.analysis import crowding, distance_metrics, dominates, hypervolume, monte_carlo, morris, sensitivity
from ueos.contracts import Problem, Variable
from ueos.evaluators import evaluate, template


@pytest.mark.parametrize(
    "name,point,want",
    [
        ("sphere", [3, 4], [25]),
        ("rosenbrock", [1, 1], [0]),
        ("rastrigin", [0, 0], [0]),
        ("ackley", [0, 0], [0]),
        ("quadratic", [1, 2], [0]),
        ("convex", [1], [1, 1]),
        ("zdt1", [0.25, 0, 0], [0.25, 0.5]),
        ("zdt2", [0.5, 0, 0], [0.5, 0.75]),
        ("zdt3", [0.5, 0, 0], [0.5, 1 - math.sqrt(0.5)]),
    ],
)
def test_analytical_references(name, point, want):
    p = template(name)
    result = evaluate(p, dict(zip([v.id for v in p.variables], point, strict=True)), 0)
    assert result.status == "OK"
    assert list(result.objectives.values()) == pytest.approx(want, abs=1e-12)


@pytest.mark.parametrize(
    "data",
    [
        dict(id="x", lower=2, upper=1, initial=1),
        dict(id="x", lower=0, upper=float("inf"), initial=1),
        dict(id="x", kind="integer", lower=0, upper=3, initial=1.2),
        dict(id="x", kind="categorical", categories=["a", "a"], initial="a"),
        dict(id="x", kind="categorical", categories=["a", "b"], initial="c"),
        dict(id="x", lower=0, upper=1, initial=True),
    ],
)
def test_bad_variables(data):
    with pytest.raises(ValidationError):
        Variable(**data)


def test_contract_problem_and_candidate_validation():
    p = template("sphere")
    raw = p.model_dump()
    raw["variables"].append(raw["variables"][0])
    with pytest.raises(ValidationError):
        Problem(**raw)
    raw = p.model_dump()
    raw["schema_version"] = "99"
    with pytest.raises(ValidationError):
        Problem(**raw)
    with pytest.raises(ValueError):
        p.candidate({"x1": float("nan"), "x2": 0})
    with pytest.raises(ValueError):
        p.candidate({"x1": 0})


def test_beam_independent_reference():
    p = template("beam")
    r = evaluate(p, {"width": 0.05, "height": 0.1}, 0)
    # Cantilever: L=1m, F=1000N, E=200GPa, rho=7850kg/m3.
    assert r.objectives["mass"] == pytest.approx(39.25)
    assert r.objectives["deflection"] == pytest.approx(0.0004)
    assert r.diagnostics["stress_pa"] == pytest.approx(12_000_000)


def test_engineering_references():
    r = evaluate(template("thermal"), {"area": 0.1, "thickness": 0.01}, 0)
    assert r.objectives["temperature"] == pytest.approx(125.05)
    r = evaluate(template("electrical"), {"resistance": 1000, "capacitance": 1e-6}, 0)
    assert r.objectives["cutoff_error"] == pytest.approx(abs(1 / (2 * math.pi * 0.001) - 160))
    r = evaluate(template("wing"), {"area": 20, "aspect_ratio": 8, "cl": 0.5}, 0)
    assert r.diagnostics["span_m"] == pytest.approx(math.sqrt(160))
    assert r.diagnostics["lift_n"] == pytest.approx(15312.5)


def test_pareto_metrics_independent():
    assert dominates([1, 2], [2, 3])
    assert not dominates([1, 3], [2, 2])
    assert not dominates([1, 2], [1, 2])
    assert hypervolume([[1, 3], [2, 2]], [4, 4]) == pytest.approx(5)
    assert hypervolume([[1, 3], [1, 3], [2, 2]], [4, 4]) == pytest.approx(5)
    with pytest.raises(ValueError):
        hypervolume([[1, 3]], [0, 4])
    assert distance_metrics([[0, 0]], [[3, 4]]) == {"gd": 5.0, "igd": 5.0}
    c = crowding([[0, 1], [0.5, 0.5], [1, 0]])
    assert math.isinf(c[0]) and c[1] == pytest.approx(2)


def test_sensitivity_and_morris():
    p = template("sphere")
    s = sensitivity(p, {"x1": 3, "x2": 4})
    assert s["derivatives"]["x1"]["f1"] == pytest.approx(6, rel=1e-6)
    assert s["derivatives"]["x2"]["f1"] == pytest.approx(8, rel=1e-6)
    s = sensitivity(p, {"x1": -5, "x2": 0})
    assert s["derivatives"]["x1"]["f1"] == pytest.approx(-10, rel=1e-3)
    assert s["normalized"]["x2"]["f1"] == 0
    m = morris(p, trajectories=8, seed=11)
    assert m["method"] == "Morris elementary effects"
    assert m["ranking"][0] in ["x1", "x2"]


def test_monte_carlo_statistics_seed_and_failure_interval():
    p = template("beam")
    spec = [{"id": "load", "distribution": "uniform", "low": 900, "high": 1100}]
    x = {"width": 0.05, "height": 0.1}
    a = monte_carlo(p, x, spec, 1000, 42)
    b = monte_carlo(p, x, spec, 1000, 42)
    assert a == b
    assert a["objectives"]["deflection"]["mean"] == pytest.approx(0.0004, rel=0.01)
    assert a["failure_probability"] == 0
    assert a["failure_interval"][1] > 0
    with pytest.raises(ValueError):
        monte_carlo(p, x, spec, 0, 42)


def test_response_abscissa_cannot_collide_with_objective_identifier():
    from ueos.contracts import Objective
    from ueos.evaluators import REGISTRY, register

    def factory():
        p = template("sphere")
        p.evaluator = "response_collision"
        p.objectives = [Objective(id="value")]
        return p

    if "response_collision" not in REGISTRY:
        register(
            "response_collision", lambda x, c, m: ({"value": float(x["x1"]) ** 2}, {}, {}), factory, "test"
        )
    result = sensitivity(factory(), {"x1": 3, "x2": 4})
    assert result["responses"]["x1"][1] == {"variable_value": 3.0, "objectives": {"value": 9.0}}
