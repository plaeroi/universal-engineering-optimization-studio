"""Seeded serial ask/tell evolution; SciPy local methods use a separate callback driver."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

import numpy as np
from scipy.optimize import Bounds, minimize

from ueos.analysis import better, crowding, ranks
from ueos.contracts import Constraint, Evaluation, Problem, Value


class StopOptimization(Exception):
    pass


def fingerprint(p: Problem) -> str:
    return hashlib.sha256(p.model_dump_json().encode()).hexdigest()


def select_nsga(pop: list[Evaluation], size: int) -> list[Evaluation]:
    valid = [e for e in pop if e.status == "OK" and e.feasible]
    invalid = sorted(
        (e for e in pop if not (e.status == "OK" and e.feasible)),
        key=lambda e: (e.status != "OK", e.violation, e.id),
    )
    chosen: list[Evaluation] = []
    for front in ranks([e.normalized for e in valid]):
        distances = crowding([valid[i].normalized for i in front])
        order = sorted(range(len(front)), key=lambda i: (-distances[i], valid[front[i]].id))
        chosen.extend(valid[front[i]] for i in order[: size - len(chosen)])
        if len(chosen) == size:
            break
    return (chosen + invalid)[:size]


class Optimizer:
    def __init__(self, problem: Problem, state: dict[str, Any] | None = None):
        self.p = problem
        self.rng = np.random.default_rng(problem.seed)
        self.population: list[Evaluation] = []
        self.children: list[Evaluation] = []
        self.count = 0
        self.generation = 0
        self.pending: dict[str, Value] | None = None
        self.reason: str | None = None
        self.best_score: float | None = None
        self.stale = 0
        if state is not None:
            if state.get("version") != 1 or state.get("problem") != fingerprint(problem):
                raise ValueError("unsupported or mismatched optimizer checkpoint")
            try:
                self.rng.bit_generator.state = state["rng"]
                self.population = [Evaluation.model_validate(e) for e in state["population"]]
                self.children = [Evaluation.model_validate(e) for e in state["children"]]
                self.count = state["count"]
                self.generation = state["generation"]
                self.pending = state["pending"]
                self.reason = state["reason"]
                self.best_score = state["best_score"]
                self.stale = state["stale"]
                if not isinstance(self.count, int) or not 0 <= self.count <= problem.budget:
                    raise ValueError("invalid evaluation count")
                if (self.count > 0 and not self.population) or len(
                    self.population
                ) > problem.algorithm.population:
                    raise ValueError("inconsistent population")
                if len(self.children) >= problem.algorithm.population or self.generation < 0:
                    raise ValueError("inconsistent generation")
                if sum(e.calls for e in self.population + self.children) > self.count:
                    raise ValueError("checkpoint count below recorded population calls")
                for e in self.population + self.children:
                    problem.candidate(e.candidate)
                if self.pending:
                    problem.candidate(self.pending)
            except (KeyError, TypeError, ValueError) as e:
                raise ValueError(f"invalid optimizer checkpoint: {e}") from e

    def checkpoint(self) -> dict[str, Any]:
        return json.loads(
            json.dumps(
                {
                    "version": 1,
                    "problem": fingerprint(self.p),
                    "rng": self.rng.bit_generator.state,
                    "population": [e.model_dump() for e in self.population],
                    "children": [e.model_dump() for e in self.children],
                    "count": self.count,
                    "generation": self.generation,
                    "pending": self.pending,
                    "reason": self.reason,
                    "best_score": self.best_score,
                    "stale": self.stale,
                },
                allow_nan=False,
            )
        )

    def random_candidate(self) -> dict[str, Value]:
        x: dict[str, Value] = {}
        for v in self.p.variables:
            if v.kind == "categorical":
                x[v.id] = str(self.rng.choice(v.categories))
            elif v.kind == "boolean":
                x[v.id] = bool(self.rng.integers(2))
            elif v.kind == "integer":
                assert v.lower is not None and v.upper is not None
                x[v.id] = int(self.rng.integers(int(v.lower), int(v.upper) + 1))
            else:
                assert v.lower is not None and v.upper is not None
                x[v.id] = float(self.rng.uniform(v.lower, v.upper))
        return x

    def _key(self, e: Evaluation) -> tuple:
        if e.status != "OK":
            return (2, 0, e.id)
        if self.p.algorithm.constraint_method == "penalty":
            return (0, e.normalized[0] + self.p.algorithm.penalty * e.violation, e.id)
        return (0 if e.feasible else 1, e.normalized[0] if e.feasible else e.violation, e.id)

    def _tournament(self) -> Evaluation:
        a, b = self.rng.choice(len(self.population), 2, replace=False)
        if self.p.algorithm.name == "nsga2":
            # Global population rank/crowding, not pairwise objective weighting.
            signature = tuple(e.id for e in self.population)
            if getattr(self, "_selection_signature", None) != signature:
                selected = select_nsga(self.population, len(self.population))
                self._selection_order = {e.id: i for i, e in enumerate(selected)}
                self._selection_signature = signature
            return min((self.population[a], self.population[b]), key=lambda e: self._selection_order[e.id])
        return min((self.population[a], self.population[b]), key=self._key)

    def _child(self) -> dict[str, Value]:
        cfg = self.p.algorithm
        if cfg.name == "de":
            i = len(self.children)
            target = self.population[i].candidate
            pool = [j for j in range(len(self.population)) if j != i]
            a, b, c = [self.population[j].candidate for j in self.rng.choice(pool, 3, replace=False)]
            forced = int(self.rng.integers(len(self.p.variables)))
            out = {}
            for j, v in enumerate(self.p.variables):
                val = float(a[v.id]) + cfg.differential_weight * (float(b[v.id]) - float(c[v.id]))
                out[v.id] = (
                    float(np.clip(val, v.lower, v.upper))
                    if self.rng.random() < cfg.crossover or j == forced
                    else target[v.id]
                )
            return out
        a = self._tournament().candidate
        b = self._tournament().candidate
        out = {}
        # Arithmetic crossover on numerics; uniform crossover on discrete labels.
        for v in self.p.variables:
            if v.kind in ("continuous", "integer"):
                assert v.lower is not None and v.upper is not None
                value = float(a[v.id])
                lo = float(v.lower)
                hi = float(v.upper)
                if self.rng.random() < cfg.crossover:
                    alpha = float(self.rng.random())
                    value = alpha * value + (1 - alpha) * float(b[v.id])
                if self.rng.random() < cfg.mutation:
                    value += float(self.rng.normal(0, 0.15 * (hi - lo)))
                value = float(np.clip(value, lo, hi))
                out[v.id] = int(round(value)) if v.kind == "integer" else value
            else:
                discrete = a[v.id] if self.rng.random() < 0.5 else b[v.id]
                if self.rng.random() < cfg.mutation:
                    discrete = self.random_candidate()[v.id]
                out[v.id] = discrete
        return out

    def ask(self) -> dict[str, Value] | None:
        if self.pending is not None:
            return self.pending.copy()
        if self.count >= self.p.budget:
            self.reason = "evaluation_budget"
            return None
        if self.generation >= self.p.termination.generations:
            self.reason = "generation_budget"
            return None
        if self.reason:
            return None
        if self.count == 0:
            x = {v.id: v.initial for v in self.p.variables}
        elif self.p.algorithm.name == "random" or len(self.population) < self.p.algorithm.population:
            x = self.random_candidate()
        else:
            x = self._child()
        self.pending = self.p.candidate(x)
        return self.pending.copy()

    def tell(self, e: Evaluation) -> None:
        if self.pending is None or self.pending != e.candidate:
            raise ValueError("tell does not match pending candidate")
        self.pending = None
        self.count += e.calls
        cfg = self.p.algorithm
        n = cfg.population
        if cfg.name == "random":
            self.population = select_nsga(self.population + [e], n)
            self.generation = self.count // n
        elif len(self.population) < n:
            self.population.append(e)
        else:
            self.children.append(e)
            if len(self.children) == n:
                if cfg.name == "de":
                    self.population = [
                        a if better(a, b) else b for a, b in zip(self.children, self.population, strict=True)
                    ]
                elif cfg.name == "nsga2":
                    self.population = select_nsga(self.population + self.children, n)
                else:
                    elites = sorted(self.population, key=self._key)[: cfg.elitism]
                    self.population = elites + sorted(self.children, key=self._key)[: n - len(elites)]
                self.children = []
                self.generation += 1
                valid = [v.normalized[0] for v in self.population if v.feasible and v.status == "OK"]
                if valid and len(self.p.objectives) == 1:
                    score = min(valid)
                    self.stale = (
                        self.stale + 1
                        if self.best_score is not None
                        and abs(score - self.best_score) <= self.p.termination.tolerance
                        else 0
                    )
                    self.best_score = score
                    if self.p.termination.stagnation and self.stale >= self.p.termination.stagnation:
                        self.reason = "stagnation_tolerance"


def local_optimize(
    p: Problem,
    call: Callable[[dict[str, Any]], Evaluation],
    stopped: Callable[[], bool],
    initial: dict[str, Any] | None = None,
) -> str:
    count = 0
    cache: tuple[tuple[float, ...], Evaluation] | None = None

    def ev(a: np.ndarray) -> Evaluation:
        nonlocal count, cache
        key = tuple(float(v) for v in a)
        if cache is not None and cache[0] == key:
            return cache[1]
        if stopped() or count >= p.budget:
            raise StopOptimization
        e = call(dict(zip([v.id for v in p.variables], key, strict=True)))
        count += e.calls
        if e.status != "OK":
            raise ValueError(e.error)
        cache = (key, e)
        return e

    def objective(a: np.ndarray) -> float:
        return ev(a).normalized[0]

    cons = []
    for c in p.constraints:

        def residual(a: np.ndarray, constraint: Constraint = c) -> float:
            r = ev(a).residuals[constraint.id]
            return (
                constraint.tolerance - (abs(r) if constraint.kind == "equality" else r)
            ) / constraint.scale

        cons.append({"type": "ineq", "fun": residual})
    x = [(initial or {}).get(v.id, v.initial) for v in p.variables]
    bounds = Bounds([v.lower for v in p.variables], [v.upper for v in p.variables])
    method = {"slsqp": "SLSQP", "lbfgsb": "L-BFGS-B", "trust-constr": "trust-constr"}[p.algorithm.name]
    try:
        result = minimize(
            objective,
            x,
            method=method,
            bounds=bounds,
            constraints=cons,
            tol=p.termination.tolerance,
            options={"maxiter": p.termination.generations},
        )
        return "solver_converged" if result.success else "solver_stopped: " + str(result.message)
    except StopOptimization:
        return "interrupted" if stopped() else "evaluation_budget"
