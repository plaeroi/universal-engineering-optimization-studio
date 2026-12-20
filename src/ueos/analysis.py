"""Explicit minimization-space metrics and bounded analysis routines."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.spatial.distance import cdist
from scipy.stats import truncnorm

from ueos.contracts import Evaluation, Problem, Uncertainty
from ueos.evaluators import REGISTRY, evaluate


def dominates(a: list[float], b: list[float]) -> bool:
    if len(a) != len(b) or not a or not np.isfinite(a + b).all():
        raise ValueError("finite equal-dimensional objective vectors required")
    # Exact dominance keeps transitivity. No pair-dependent epsilon relation.
    return all(x <= y for x, y in zip(a, b, strict=True)) and any(x < y for x, y in zip(a, b, strict=True))


def ranks(points: list[list[float]]) -> list[list[int]]:
    n = len(points)
    dominated: list[list[int]] = [[] for _ in points]
    count = [0] * n
    for i in range(n):
        for j in range(i + 1, n):
            if dominates(points[i], points[j]):
                dominated[i].append(j)
                count[j] += 1
            elif dominates(points[j], points[i]):
                dominated[j].append(i)
                count[i] += 1
    front = [i for i in range(n) if count[i] == 0]
    result = []
    while front:
        result.append(front)
        nxt = []
        for i in front:
            for j in dominated[i]:
                count[j] -= 1
                if count[j] == 0:
                    nxt.append(j)
        front = sorted(nxt)
    return result


def crowding(points: list[list[float]]) -> list[float]:
    n = len(points)
    d = [0.0] * n
    if n <= 2:
        return [math.inf] * n
    for k in range(len(points[0])):
        order = sorted(range(n), key=lambda i: (points[i][k], i))
        span = points[order[-1]][k] - points[order[0]][k]
        if span == 0:
            continue
        d[order[0]] = d[order[-1]] = math.inf
        for j in range(1, n - 1):
            d[order[j]] += (points[order[j + 1]][k] - points[order[j - 1]][k]) / span
    return d


def better(a: Evaluation, b: Evaluation) -> bool:
    if a.status != "OK":
        return False
    if b.status != "OK":
        return True
    if a.feasible != b.feasible:
        return a.feasible
    if not a.feasible:
        return a.violation < b.violation
    return dominates(a.normalized, b.normalized)


def pareto(evaluations: list[Evaluation]) -> list[Evaluation]:
    valid = [e for e in evaluations if e.status == "OK" and e.feasible]
    if not valid:
        return []
    # Retain duplicate objective vectors as distinct evaluated designs.
    if len(valid[0].normalized) == 1:
        best = min(e.normalized[0] for e in valid)
        return [e for e in valid if e.normalized[0] == best]
    if len(valid[0].normalized) == 2:
        selected = []
        best_y = math.inf
        last: tuple[float, ...] | None = None
        for e in sorted(valid, key=lambda e: tuple(e.normalized)):
            key = tuple(e.normalized)
            if key[1] < best_y or key == last:
                selected.append(e)
                best_y = key[1]
                last = key
        return sorted(selected, key=lambda e: e.id)
    archive: list[Evaluation] = []
    for e in valid:
        if not any(dominates(a.normalized, e.normalized) for a in archive):
            archive = [a for a in archive if not dominates(e.normalized, a.normalized)] + [e]
    return archive


def hypervolume(points: list[list[float]], reference: list[float]) -> float:
    if len(reference) != 2 or not np.isfinite(reference).all():
        raise ValueError("finite 2D minimization-space reference required")
    if any(
        len(p) != 2 or not np.isfinite(p).all() or any(a > b for a, b in zip(p, reference, strict=True))
        for p in points
    ):
        raise ValueError("reference must weakly dominate all points in minimization space")
    area = 0.0
    y = reference[1]
    for a, b in sorted(set(tuple(p) for p in points)):
        if b < y:
            area += (reference[0] - a) * (y - b)
            y = b
    return area


def distance_metrics(points: list[list[float]], reference: list[list[float]]) -> dict[str, float]:
    a = np.asarray(points)
    b = np.asarray(reference)
    if a.ndim != 2 or b.ndim != 2 or not len(a) or not len(b) or a.shape[1] != b.shape[1]:
        raise ValueError("nonempty compatible reference and approximation sets required")
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("finite sets required")
    d = cdist(a, b)
    return {"gd": float(np.mean(d.min(axis=1))), "igd": float(np.mean(d.min(axis=0)))}


def _values(p: Problem, x: dict[str, Any], parameters: dict[str, float] | None = None) -> Evaluation:
    e = evaluate(p, x, 0, parameters)
    if e.status != "OK":
        raise ValueError(e.error)
    return e


def sensitivity(p: Problem, x: dict[str, Any], method: str = "central", step: float = 1e-5) -> dict[str, Any]:
    if method not in ("forward", "central") or not math.isfinite(step) or step <= 0:
        raise ValueError("positive finite step and central/forward method required")
    if any(v.kind != "continuous" for v in p.variables):
        raise ValueError("continuous variables required")
    base = _values(p, x)
    derivatives: dict[str, dict[str, Any]] = {}
    normalized: dict[str, dict[str, Any]] = {}
    schemes = {}
    responses: dict[str, list[dict[str, Any]]] = {}
    for v in p.variables:
        assert v.lower is not None and v.upper is not None
        value = float(x[v.id])
        h = step * (v.scale or max(v.upper - v.lower, abs(value), 1e-12))
        lo = max(v.lower, value - h)
        hi = min(v.upper, value + h)
        if hi == lo:
            derivatives[v.id] = {o.id: None for o in p.objectives}
            normalized[v.id] = derivatives[v.id]
            continue
        if method == "forward" and hi > value:
            lo = value
        left = _values(p, {**x, v.id: lo})
        right = _values(p, {**x, v.id: hi})
        responses[v.id] = [
            {"variable_value": lo, "objectives": left.objectives},
            {"variable_value": value, "objectives": base.objectives},
            {"variable_value": hi, "objectives": right.objectives},
        ]
        derivatives[v.id] = {
            o.id: (right.objectives[o.id] - left.objectives[o.id]) / (hi - lo) for o in p.objectives
        }
        normalized[v.id] = {
            o.id: (d * value / base.objectives[o.id] if base.objectives[o.id] != 0 else None)
            for o in p.objectives
            for d in [derivatives[v.id][o.id]]
        }
        schemes[v.id] = "central" if value - lo == hi - value else "one-sided/clipped secant"
    return {
        "method": method,
        "step": step,
        "derivatives": derivatives,
        "normalized": normalized,
        "schemes": schemes,
        "responses": responses,
        "note": "Local finite differences; normalized elasticity undefined at zero objective.",
    }


def morris(p: Problem, trajectories: int = 10, seed: int = 42) -> dict[str, Any]:
    if not 2 <= trajectories <= 100:
        raise ValueError("2..100 trajectories required")
    if any(v.kind != "continuous" or v.lower == v.upper for v in p.variables):
        raise ValueError("nonconstant continuous variables required")
    rng = np.random.default_rng(seed)
    effects: dict[str, list[list[float]]] = {v.id: [] for v in p.variables}
    delta = 2 / 3
    for _ in range(trajectories):
        direction = rng.choice([-1, 1], len(p.variables))
        z = rng.choice([0.0, 1 / 3], len(p.variables))
        z = np.where(direction > 0, z, z + delta)

        def decode(t: np.ndarray) -> dict[str, float]:
            out = {}
            for i, v in enumerate(p.variables):
                assert v.lower is not None and v.upper is not None
                out[v.id] = float(np.clip(v.lower + (v.upper - v.lower) * t[i], v.lower, v.upper))
            return out

        current = _values(p, decode(z))
        for i in rng.permutation(len(z)):
            zz = z.copy()
            zz[i] += direction[i] * delta
            nxt = _values(p, decode(zz))
            effects[p.variables[i].id].append(
                [
                    (nxt.objectives[o.id] - current.objectives[o.id]) / (direction[i] * delta)
                    for o in p.objectives
                ]
            )
            z = zz
            current = nxt
    summary = {
        key: {
            "mu": np.mean(a, axis=0).tolist(),
            "mu_star": np.mean(np.abs(a), axis=0).tolist(),
            "sigma": np.std(a, axis=0, ddof=1).tolist(),
        }
        for key, a in effects.items()
    }
    return {
        "method": "Morris elementary effects",
        "trajectories": trajectories,
        "seed": seed,
        "levels": 4,
        "effects": summary,
        "ranking": sorted(summary, key=lambda k: -summary[k]["mu_star"][0]),
        "rankings": {
            o.id: [key for _, key in sorted((-summary[k]["mu_star"][i], k) for k in summary)]
            for i, o in enumerate(p.objectives)
        },
        "note": "Effects per unit normalized variable range, in original objective units; not Sobol indices.",
    }


def samples(p: Problem, specs: list[Uncertainty], count: int, seed: int) -> list[dict[str, float]]:
    if not 2 <= count <= 10000:
        raise ValueError("sample count must be 2..10000")
    if len({s.id for s in specs}) != len(specs) or not {s.id for s in specs} <= set(
        REGISTRY[p.evaluator].parameters
    ):
        raise ValueError("uncertain parameters must be unique registered environmental parameters")
    rng = np.random.default_rng(seed)
    columns = {}
    for s in specs:
        if s.distribution == "uniform":
            assert s.low is not None and s.high is not None
            a = rng.uniform(s.low, s.high, count)
        elif s.distribution == "normal":
            a = rng.normal(s.mean, s.std, count)
        else:
            assert s.low is not None and s.high is not None
            a = truncnorm.rvs(
                (s.low - s.mean) / s.std,
                (s.high - s.mean) / s.std,
                loc=s.mean,
                scale=s.std,
                size=count,
                random_state=rng,
            )
        columns[s.id] = a
    return [{key: float(a[i]) for key, a in columns.items()} for i in range(count)]


def summarize(
    evaluations: list[Evaluation], p: Problem, seed: int, probability: float = 0.95, risk: float = 1
) -> dict[str, Any]:
    n = len(evaluations)
    failures = sum(not e.feasible or e.status != "OK" for e in evaluations)
    phat = failures / n
    z = 1.959963984540054
    denom = 1 + z * z / n
    center = (phat + z * z / (2 * n)) / denom
    half = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n)) / denom
    stats: dict[str, dict[str, Any]] = {}
    for o in p.objectives:
        a = [e.objectives[o.id] for e in evaluations if e.status == "OK"]
        if not a:
            stats[o.id] = {"valid_samples": 0}
            continue
        mean = float(np.mean(a))
        sd = float(np.std(a, ddof=1)) if len(a) > 1 else 0.0
        stats[o.id] = {
            "valid_samples": len(a),
            "mean": mean,
            "std": sd,
            "standard_error": sd / math.sqrt(len(a)),
            "quantiles": np.quantile(a, [0.05, 0.5, 0.95]).tolist(),
            "values": a,
            "mean_std": mean + (1 if o.direction == "min" else -1) * risk * sd,
            "observed_worst": max(a) if o.direction == "min" else min(a),
        }
    return {
        "samples": n,
        "seed": seed,
        "objectives": stats,
        "failure_probability": phat,
        "failure_standard_error": math.sqrt(phat * (1 - phat) / n),
        "failure_interval": [max(0, center - half), min(1, center + half)],
        "confidence": 0.95,
        "probability_threshold": probability,
        "empirical_chance_feasible": 1 - phat >= probability,
        "confidence_chance_feasible": 1 - min(1, center + half) >= probability,
        "failed_evaluations": sum(e.status != "OK" for e in evaluations),
        "note": "Monte Carlo estimates; 95% Wilson interval for failure probability, no guaranteed bound.",
    }


def monte_carlo(
    p: Problem,
    x: dict[str, Any],
    parameters: list[dict[str, Any]],
    count: int = 100,
    seed: int = 42,
    probability: float = 0.95,
    risk: float = 1,
) -> dict[str, Any]:
    if not 0 < probability <= 1 or not math.isfinite(risk) or risk < 0:
        raise ValueError("invalid probability/risk")
    specs = [Uncertainty.model_validate(u) for u in parameters]
    draws = samples(p, specs, count, seed)
    es = [evaluate(p, x, i, draw) for i, draw in enumerate(draws)]
    return summarize(es, p, seed, probability, risk)


def compare(a: Evaluation, b: Evaluation) -> dict[str, Any]:
    if a.status != "OK" or b.status != "OK":
        raise ValueError("successful evaluations required")
    return {
        "a": a.id,
        "b": b.id,
        "objective_deltas": {k: b.objectives[k] - v for k, v in a.objectives.items()},
        "constraint_deltas": {k: b.residuals[k] - v for k, v in a.residuals.items()},
        "a_feasible": a.feasible,
        "b_feasible": b.feasible,
        "relation": "a dominates" if better(a, b) else "b dominates" if better(b, a) else "incomparable/tied",
        "provenance": [a.evaluator_version, b.evaluator_version],
    }
