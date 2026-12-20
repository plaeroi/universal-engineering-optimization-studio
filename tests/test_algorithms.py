import pytest

from ueos.algorithms import Optimizer, local_optimize
from ueos.analysis import pareto
from ueos.contracts import Algorithm, Variable
from ueos.evaluators import evaluate, template


@pytest.mark.parametrize("algorithm", ["random", "de", "ga", "nsga2"])
@pytest.mark.parametrize("budget", [1, 7, 31])
def test_seed_bounds_budget_and_checkpoint(algorithm, budget):
    p = template("convex" if algorithm == "nsga2" else "sphere")
    p.algorithm = Algorithm(name=algorithm, population=8)
    p.budget = budget

    def run(opt, count):
        out = []
        for _ in range(count):
            x = opt.ask()
            if x is None:
                break
            p.candidate(x)
            e = evaluate(p, x, opt.count)
            opt.tell(e)
            out.append(x)
        return out

    full = Optimizer(p)
    a = run(full, budget)
    half = Optimizer(p)
    b = run(half, budget // 2)
    restored = Optimizer(p, half.checkpoint())
    b += run(restored, budget - budget // 2)
    assert a == b
    assert len(a) == budget
    assert restored.ask() is None


@pytest.mark.parametrize("algorithm", ["random", "ga", "nsga2"])
def test_mixed_candidate_sampling(algorithm):
    p = template("convex" if algorithm == "nsga2" else "sphere")
    p.variables = [
        Variable(id="x", kind="integer", lower=0, upper=5, initial=2),
        Variable(id="category", kind="categorical", categories=["a", "b"], initial="a"),
        Variable(id="enabled", kind="boolean", initial=True),
    ]
    p.algorithm = Algorithm(name=algorithm, population=8)
    p.budget = 20
    opt = Optimizer(p)
    for i in range(20):
        x = opt.ask()
        p.candidate(x)
        # Sampling/selection tests use an independent typed mixed evaluator.
        from ueos.contracts import Evaluation

        val = float(x["x"])
        opt.tell(
            Evaluation(
                id=i,
                candidate=x,
                objectives={"f1": val},
                normalized=[val] * (2 if algorithm == "nsga2" else 1),
                feasible=True,
            )
        )


@pytest.mark.parametrize("method", ["slsqp", "lbfgsb", "trust-constr"])
def test_local_quadratic(method):
    p = template("sphere")
    p.variables[0].initial = 3
    p.variables[1].initial = -2
    p.algorithm = Algorithm(name=method)
    p.budget = 150
    results = []

    def call(x):
        assert len(results) < p.budget
        e = evaluate(p, x, len(results))
        results.append(e)
        return e

    reason = local_optimize(p, call, lambda: False)
    assert min(e.objectives["f1"] for e in results) < 1e-6
    assert reason in ["solver_converged", "evaluation_budget"]


def test_nsga_front_coverage():
    p = template("convex")
    p.algorithm = Algorithm(name="nsga2", population=32)
    p.budget = 600
    opt = Optimizer(p)
    es = []
    while (x := opt.ask()) is not None:
        e = evaluate(p, x, len(es))
        es.append(e)
        opt.tell(e)
    front = pareto(es)
    assert len(front) > 30
    assert min(e.candidate["x1"] for e in front) < 0.2
    assert max(e.candidate["x1"] for e in front) > 1.8


def test_checkpoint_rejects_tampering():
    p = template("sphere")
    opt = Optimizer(p)
    c = opt.checkpoint()
    c["version"] = 99
    with pytest.raises(ValueError):
        Optimizer(p, c)
