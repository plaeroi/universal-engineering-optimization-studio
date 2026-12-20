import math

import pytest

from ueos.algorithms import Optimizer
from ueos.analysis import distance_metrics, pareto
from ueos.contracts import Algorithm
from ueos.evaluators import evaluate, template


@pytest.mark.parametrize("name", ["zdt1", "zdt2", "zdt3"])
def test_nsga_against_independent_zdt_reference(name):
    p = template(name)
    p.algorithm = Algorithm(name="nsga2", population=32)
    p.budget = 1600
    o = Optimizer(p)
    results = []
    while (x := o.ask()) is not None:
        r = evaluate(p, x, len(results))
        results.append(r)
        o.tell(r)
    # Formula-only reference set, independently filtered without production ranking.
    reference = []
    for i in range(201):
        a = i / 200
        b = 1 - a * a if name == "zdt2" else 1 - math.sqrt(a)
        if name == "zdt3":
            b -= a * math.sin(10 * math.pi * a)
        reference.append([a, b])
    reference = [
        a
        for i, a in enumerate(reference)
        if not any(
            b[0] <= a[0] and b[1] <= a[1] and (b[0] < a[0] or b[1] < a[1])
            for j, b in enumerate(reference)
            if i != j
        )
    ]
    front = [e.normalized for e in pareto(results)]
    metrics = distance_metrics(front, reference)
    assert metrics["igd"] < 0.2, metrics
    assert metrics["gd"] < 0.2, metrics


@pytest.mark.parametrize("name", ["random", "de", "ga"])
def test_single_objective_retains_feasible_best(name):
    p = template("sphere")
    p.algorithm = Algorithm(name=name, population=12)
    p.budget = 120
    p.variables[0].initial = 3.0
    p.variables[1].initial = 4.0
    o = Optimizer(p)
    best = 25.0
    for i in range(p.budget):
        x = o.ask()
        e = evaluate(p, x, i)
        o.tell(e)
        feasible = [r.objectives["f1"] for r in o.population if r.feasible]
        if feasible:
            current = min(feasible)
            assert current <= best + 1e-12
            best = current
    assert best < 5
