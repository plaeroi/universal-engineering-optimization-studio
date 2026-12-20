"""Versioned, closed contracts. No expression language or automatic unit conversion."""

from __future__ import annotations

import json
import math
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Value = float | int | str | bool


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, validate_assignment=True, strict=True)


class Variable(Contract):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
    name: str = ""
    kind: Literal["continuous", "integer", "categorical", "boolean"] = "continuous"
    lower: float | None = None
    upper: float | None = None
    initial: Any
    categories: list[str] = Field(default_factory=list, max_length=100)
    unit: str = "1"
    description: str = ""
    scale: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def valid(self) -> Variable:
        if self.kind in ("continuous", "integer"):
            if self.lower is None or self.upper is None or self.lower > self.upper:
                raise ValueError("ordered finite numerical bounds required")
            if self.kind == "integer" and (not self.lower.is_integer() or not self.upper.is_integer()):
                raise ValueError("integer bounds required")
        elif self.kind == "categorical":
            if not self.categories or len(set(self.categories)) != len(self.categories):
                raise ValueError("unique nonempty categories required")
            if any(not c for c in self.categories):
                raise ValueError("empty category")
        self.check(self.initial)
        return self

    def check(self, value: Any) -> Value:
        if self.kind == "boolean":
            if type(value) is not bool:
                raise ValueError(f"{self.id}: boolean required")
        elif self.kind == "categorical":
            if not isinstance(value, str) or value not in self.categories:
                raise ValueError(f"{self.id}: unknown category")
        else:
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
                raise ValueError(f"{self.id}: finite number required")
            if self.lower is None or self.upper is None or not self.lower <= value <= self.upper:
                raise ValueError(f"{self.id}: outside bounds")
            if self.kind == "integer" and int(value) != value:
                raise ValueError(f"{self.id}: integer required")
        return value


class Objective(Contract):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
    direction: Literal["min", "max"] = "min"
    unit: str = "1"
    description: str = ""
    source: str = "evaluator"


class Constraint(Contract):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
    kind: Literal["inequality", "equality"] = "inequality"
    tolerance: float = Field(default=1e-8, ge=0)
    scale: float = Field(default=1, gt=0)
    unit: str = "1"
    description: str = ""


class Algorithm(Contract):
    name: Literal["random", "slsqp", "lbfgsb", "trust-constr", "de", "ga", "nsga2"] = "random"
    population: int = Field(default=24, ge=4, le=500)
    mutation: float = Field(default=0.15, gt=0, le=1)
    differential_weight: float = Field(default=0.8, gt=0, le=2)
    crossover: float = Field(default=0.9, ge=0, le=1)
    elitism: int = Field(default=1, ge=1, le=20)
    penalty: float = Field(default=100, gt=0)
    constraint_method: Literal["dominance", "penalty"] = "dominance"


class Termination(Contract):
    generations: int = Field(default=1000, ge=1, le=1_000_000)
    seconds: float = Field(default=60, gt=0, le=86400)
    tolerance: float = Field(default=1e-8, gt=0)
    stagnation: int | None = Field(default=None, ge=2, le=100000)
    evaluation_timeout: float = Field(default=10, gt=0, le=3600)


class Uncertainty(Contract):
    id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
    distribution: Literal["uniform", "normal", "truncated_normal"]
    low: float | None = None
    high: float | None = None
    mean: float = 0
    std: float = Field(default=1, gt=0)

    @model_validator(mode="after")
    def valid(self) -> Uncertainty:
        if self.distribution != "normal":
            if self.low is None or self.high is None or self.low >= self.high:
                raise ValueError("low < high required")
        return self


class Robust(Contract):
    parameters: list[Uncertainty] = Field(min_length=1, max_length=20)
    samples: int = Field(default=32, ge=2, le=10000)
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    formulation: Literal["mean", "mean_std", "observed_worst"] = "mean_std"
    risk: float = Field(default=1, ge=0)
    probability: float = Field(default=0.95, gt=0, le=1)


class Problem(Contract):
    schema_version: Literal["1.0"] = "1.0"
    id: str = Field(default="problem", pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
    name: str = Field(default="Untitled study", max_length=200)
    variables: list[Variable] = Field(min_length=1, max_length=50)
    objectives: list[Objective] = Field(min_length=1, max_length=8)
    constraints: list[Constraint] = Field(default_factory=list, max_length=50)
    evaluator: str = Field(max_length=100)
    algorithm: Algorithm = Field(default_factory=Algorithm)
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    budget: int = Field(default=200, ge=1, le=100000)
    termination: Termination = Field(default_factory=Termination)
    metadata: dict[str, Any] = Field(default_factory=dict)
    robust: Robust | None = None

    @model_validator(mode="after")
    def valid(self) -> Problem:
        try:
            json.dumps(self.metadata, allow_nan=False)
        except (ValueError, TypeError) as exc:
            raise ValueError("metadata must be finite JSON data") from exc
        if self.robust and self.algorithm.name in ("slsqp", "lbfgsb", "trust-constr"):
            raise ValueError(
                "robust optimization requires a derivative-free algorithm; "
                "empirical chance residuals are discontinuous"
            )
        for group in (self.variables, self.objectives, self.constraints):
            ids = [v.id for v in group]
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate identifiers")
        if self.algorithm.name in ("slsqp", "lbfgsb", "trust-constr", "de"):
            if any(v.kind != "continuous" for v in self.variables):
                raise ValueError("this algorithm supports continuous variables only")
        if self.algorithm.name not in ("nsga2", "random") and len(self.objectives) != 1:
            raise ValueError("single-objective algorithm requires exactly one objective")
        if self.algorithm.name == "nsga2" and len(self.objectives) < 2:
            raise ValueError("NSGA-II requires multiple objectives")
        if self.algorithm.name == "lbfgsb" and self.constraints:
            raise ValueError("L-BFGS-B supports bounds only")
        if self.algorithm.elitism >= self.algorithm.population:
            raise ValueError("elitism must be less than population")
        return self

    def candidate(self, x: dict[str, Any]) -> dict[str, Value]:
        if set(x) != {v.id for v in self.variables}:
            raise ValueError("candidate keys must exactly match variables")
        return {v.id: v.check(x[v.id]) for v in self.variables}


class Evaluation(Contract):
    id: int
    candidate: dict[str, Value]
    objectives: dict[str, float] = Field(default_factory=dict)
    residuals: dict[str, float] = Field(default_factory=dict)
    normalized: list[float] = Field(default_factory=list)
    violations: dict[str, float] = Field(default_factory=dict)
    violation: float = 0
    feasible: bool = False
    status: Literal["OK", "FAILED", "TIMEOUT"] = "OK"
    duration: float = 0
    error: str | None = None
    diagnostics: dict[str, Any] = Field(default_factory=dict)
    calls: int = 1
    evaluator_version: str = "1.0"
