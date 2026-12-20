"""Trusted analytical models. All model inputs use SI units unless dimensionless."""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np

from ueos.contracts import Constraint, Evaluation, Objective, Problem, Value, Variable


@dataclass(frozen=True)
class Context:
    seed: int
    evaluation_id: int
    parameters: dict[str, float]


class Evaluator(Protocol):
    def __call__(
        self, candidate: dict[str, Value], context: Context, metadata: dict[str, Any], /
    ) -> tuple[dict[str, float], dict[str, float], dict[str, Any]]: ...


@dataclass
class Registration:
    function: Evaluator
    factory: Callable[[], Problem]
    description: str
    parameters: tuple[str, ...] = ()
    version: str = "1.0"


REGISTRY: dict[str, Registration] = {}


def register(
    name: str,
    function: Evaluator,
    factory: Callable[[], Problem],
    description: str,
    parameters: tuple[str, ...] = (),
) -> None:
    if name in REGISTRY:
        raise ValueError("evaluator already registered")
    REGISTRY[name] = Registration(function, factory, description, parameters)


def template(name: str) -> Problem:
    if name not in REGISTRY:
        raise ValueError("unsupported evaluator")
    return REGISTRY[name].factory()


def validate_problem(p: Problem) -> None:
    ref = template(p.evaluator)
    if [v.id for v in p.variables] != [v.id for v in ref.variables]:
        raise ValueError("evaluator variable identifiers/order mismatch")
    if {v.id for v in p.objectives} != {v.id for v in ref.objectives}:
        raise ValueError("evaluator objective identifiers mismatch")
    if {c.id for c in p.constraints} != {c.id for c in ref.constraints}:
        raise ValueError("evaluator constraint identifiers mismatch")
    for actual, expected in zip(p.variables, ref.variables, strict=True):
        if actual.kind != expected.kind:
            raise ValueError("registered evaluator variable type mismatch")
        if actual.unit != expected.unit:
            raise ValueError("registered evaluator variable unit mismatch; convert inputs explicitly")
        if p.evaluator in ("beam", "wing", "thermal", "electrical") and (
            actual.lower is None or actual.lower <= 0
        ):
            raise ValueError("positive engineering geometry/component bounds required")
        if p.evaluator.startswith("zdt") and (
            actual.lower is None or actual.upper is None or actual.lower < 0 or actual.upper > 1
        ):
            raise ValueError("ZDT domains are [0,1]")
    for actual_group, expected_group in ((p.objectives, ref.objectives), (p.constraints, ref.constraints)):
        expected_units = {c.id: c.unit for c in expected_group}
        if any(c.unit != expected_units[c.id] for c in actual_group):
            raise ValueError("registered evaluator output unit mismatch")
    if p.robust:
        ids = [u.id for u in p.robust.parameters]
        if len(ids) != len(set(ids)) or not set(ids) <= set(REGISTRY[p.evaluator].parameters):
            raise ValueError("unsupported/duplicate uncertain parameters")
        if p.budget < p.robust.samples:
            raise ValueError("budget must cover one full robust candidate")


def evaluate(
    p: Problem, candidate: dict[str, Any], index: int, parameters: dict[str, float] | None = None
) -> Evaluation:
    x = p.candidate(candidate)
    start = time.perf_counter()
    try:
        r = REGISTRY[p.evaluator]
        f, g, diagnostics = r.function(x, Context(p.seed, index, parameters or {}), p.metadata)
        if set(f) != {o.id for o in p.objectives} or set(g) != {c.id for c in p.constraints}:
            raise ValueError("evaluator returned missing or unknown outputs")
        if any(
            isinstance(v, bool) or not isinstance(v, (float, int)) or not math.isfinite(v)
            for v in [*f.values(), *g.values()]
        ):
            raise ValueError("nonfinite or nonnumeric evaluator output")
        violations = {
            c.id: max(0.0, (abs(g[c.id]) if c.kind == "equality" else g[c.id]) - c.tolerance) / c.scale
            for c in p.constraints
        }
        result = Evaluation(
            id=index,
            candidate=x,
            objectives=f,
            residuals=g,
            normalized=[f[o.id] * (1 if o.direction == "min" else -1) for o in p.objectives],
            violations=violations,
            violation=sum(violations.values()),
            feasible=not any(violations.values()),
            diagnostics=diagnostics,
            evaluator_version=r.version,
        )
        # Reject non-JSON/nonfinite diagnostics rather than corrupt durable records.
        import json

        json.dumps(result.model_dump(), allow_nan=False)
    except Exception as e:
        result = Evaluation(id=index, candidate=x, status="FAILED", error=f"{type(e).__name__}: {e}")
    result.duration = time.perf_counter() - start
    if result.duration > p.termination.evaluation_timeout:
        result.status = "TIMEOUT"
        result.feasible = False
        result.error = "evaluation exceeded cooperative timeout (call completed)"
    return result


def _benchmark(name: str) -> Registration:
    n = 1 if name == "convex" else 3 if name.startswith("zdt") else 2

    def factory() -> Problem:
        lo, hi = (0.0, 1.0) if name.startswith("zdt") else (-5.0, 5.0)
        return Problem(
            id=name,
            name=name.replace("zdt", "ZDT").title(),
            evaluator=name,
            variables=[Variable(id=f"x{i + 1}", lower=lo, upper=hi, initial=(lo + hi) / 2) for i in range(n)],
            objectives=[
                Objective(id=f"f{i + 1}")
                for i in range(2 if name in ("convex", "zdt1", "zdt2", "zdt3") else 1)
            ],
            constraints=[Constraint(id="sum", scale=3)] if name == "quadratic" else [],
        )

    def function(
        x: dict[str, Value], ctx: Context, meta: dict[str, Any]
    ) -> tuple[dict[str, float], dict[str, float], dict[str, Any]]:
        a = np.array(list(x.values()), dtype=float)
        g: dict[str, float] = {}
        if name == "sphere":
            f = [float(a @ a)]
        elif name == "rosenbrock":
            f = [float(np.sum(100 * (a[1:] - a[:-1] ** 2) ** 2 + (1 - a[:-1]) ** 2))]
        elif name == "rastrigin":
            f = [float(10 * len(a) + np.sum(a * a - 10 * np.cos(2 * np.pi * a)))]
        elif name == "ackley":
            f = [
                float(
                    -20 * np.exp(-0.2 * np.sqrt(np.mean(a * a)))
                    - np.exp(np.mean(np.cos(2 * np.pi * a)))
                    + 20
                    + math.e
                )
            ]
        elif name == "quadratic":
            f = [float((a[0] - 1) ** 2 + (a[1] - 2) ** 2)]
            g = {"sum": float(a.sum() - 3)}
        elif name == "convex":
            f = [float(a[0] ** 2), float((a[0] - 2) ** 2)]
        else:
            gg = 1 + 9 * float(np.mean(a[1:]))
            ratio = float(a[0] / gg)
            h = 1 - ratio**2 if name == "zdt2" else 1 - math.sqrt(ratio)
            if name == "zdt3":
                h -= ratio * math.sin(10 * math.pi * a[0])
            f = [float(a[0]), gg * h]
        return {f"f{i + 1}": v for i, v in enumerate(f)}, g, {}

    return Registration(function, factory, f"Analytical {name}; see docs/scientific-methodology.md")


def _engineering(name: str) -> Registration:
    definitions: dict[
        str,
        tuple[
            list[tuple[str, float, float, float, str]], list[tuple[str, str]], list[tuple[str, str, float]]
        ],
    ] = {
        "beam": (
            [("width", 0.01, 0.2, 0.05, "m"), ("height", 0.02, 0.3, 0.1, "m")],
            [("mass", "kg"), ("deflection", "m")],
            [("stress", "Pa", 250e6), ("deflection_limit", "m", 0.005)],
        ),
        "wing": (
            [("area", 5, 50, 20, "m²"), ("aspect_ratio", 3, 15, 8, "1"), ("cl", 0.2, 1.2, 0.5, "1")],
            [("drag", "N"), ("weight_proxy", "kg")],
            [("lift", "N", 15000), ("span", "m", 20), ("stall", "1", 1.2)],
        ),
        "thermal": (
            [("area", 0.01, 0.5, 0.1, "m²"), ("thickness", 0.001, 0.05, 0.01, "m")],
            [("temperature", "°C"), ("mass", "kg")],
            [("temperature_limit", "K", 75)],
        ),
        "electrical": (
            [("resistance", 100, 10000, 1000, "Ω"), ("capacitance", 1e-8, 1e-4, 1e-6, "F")],
            [("cutoff_error", "Hz"), ("power", "W")],
            [("power_limit", "W", 0.25)],
        ),
    }
    variables, objectives, constraints = definitions[name]

    def factory() -> Problem:
        return Problem(
            id=name,
            name=f"{name.title()} analytical design",
            evaluator=name,
            variables=[
                Variable(id=i, lower=lo, upper=hi, initial=initial, unit=u)
                for i, lo, hi, initial, u in variables
            ],
            objectives=[Objective(id=i, unit=u) for i, u in objectives],
            constraints=[Constraint(id=i, unit=u, scale=s) for i, u, s in constraints],
        )

    def function(
        x: dict[str, Value], ctx: Context, meta: dict[str, Any]
    ) -> tuple[dict[str, float], dict[str, float], dict[str, Any]]:
        a = {k: float(v) for k, v in x.items()}
        par = ctx.parameters
        if any(v <= 0 for v in a.values()) or any(not math.isfinite(v) or v < 0 for v in par.values()):
            raise ValueError("positive geometry/components and nonnegative environmental inputs required")
        if name == "beam":
            b, h = a["width"], a["height"]
            load = par.get("load", 1000.0)
            inertia = b * h**3 / 12
            stress = 6 * load / (b * h * h)
            d = load / (3 * 200e9 * inertia)
            return (
                {"mass": 7850 * b * h, "deflection": d},
                {"stress": stress - 250e6, "deflection_limit": d - 0.005},
                {
                    "stress_pa": stress,
                    "inertia_m4": inertia,
                    "assumptions": "1m cantilever, tip load; E=200GPa, rho=7850kg/m3",
                },
            )
        if name == "wing":
            s, ar, cl = a["area"], a["aspect_ratio"], a["cl"]
            rho = par.get("density", 1.225)
            q = 0.5 * rho * 50**2
            span = math.sqrt(s * ar)
            lift = q * s * cl
            drag = q * s * (0.02 + cl**2 / (math.pi * 0.8 * ar))
            return (
                {"drag": drag, "weight_proxy": 4 * s * (ar / 8) ** 0.5},
                {"lift": 15000 - lift, "span": span - 20, "stall": cl - 1.2},
                {
                    "span_m": span,
                    "lift_n": lift,
                    "assumptions": "50m/s, CD0=.02, e=.8; illustrative weight proxy, no CFD",
                },
            )
        if name == "thermal":
            area, t = a["area"], a["thickness"]
            power = par.get("heat", 100.0)
            temperature = 25 + power * (t / (200 * area) + 1 / (10 * area))
            return (
                {"temperature": temperature, "mass": 2700 * area * t},
                {"temperature_limit": temperature - 100},
                {"assumptions": "1D steady conduction plus convection, k=200W/mK, h=10W/m²K, ambient=25°C"},
            )
        resistance, cap = a["resistance"], a["capacitance"]
        voltage = par.get("voltage", 5.0)
        cutoff = 1 / (2 * math.pi * resistance * cap)
        power = voltage**2 / resistance
        return (
            {"cutoff_error": abs(cutoff - 160), "power": power},
            {"power_limit": power - 0.25},
            {
                "cutoff_hz": cutoff,
                "assumptions": "Ideal unloaded first-order RC, target 160Hz; DC resistor power proxy",
            },
        )

    params = {"beam": ("load",), "wing": ("density",), "thermal": ("heat",), "electrical": ("voltage",)}
    return Registration(function, factory, f"Illustrative SI {name} analytical model", params[name])


for _name in ["sphere", "rosenbrock", "rastrigin", "ackley", "quadratic", "convex", "zdt1", "zdt2", "zdt3"]:
    REGISTRY[_name] = _benchmark(_name)
for _name in ["beam", "wing", "thermal", "electrical"]:
    REGISTRY[_name] = _engineering(_name)
