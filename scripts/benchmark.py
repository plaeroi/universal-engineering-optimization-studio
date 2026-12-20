"""Measured local qualification, not a guarantee of production throughput."""

from __future__ import annotations

import json
import os
import platform
import statistics
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

from fastapi.testclient import TestClient

from ueos.api import create_app
from ueos.contracts import Algorithm
from ueos.engine import Engine
from ueos.evaluators import evaluate, template


def main() -> None:
    p = template("sphere")
    x = {"x1": 3, "x2": 4}
    n = 2000
    start = time.perf_counter()
    for i in range(n):
        evaluate(p, x, i)
    elapsed = time.perf_counter() - start
    result = {
        "hardware": {
            "platform": platform.platform(),
            "cpu": os.environ.get("PROCESSOR_IDENTIFIER", platform.processor()),
            "logical_cpus": os.cpu_count(),
        },
        "runtime": {
            "python": platform.python_version(),
            **{k: version(k) for k in ("numpy", "scipy", "fastapi", "pydantic")},
        },
        "analytical_evaluation": {"samples": n, "seconds": elapsed, "per_second": n / elapsed},
        "algorithms": {},
    }
    with tempfile.TemporaryDirectory(prefix="ueos-bench-") as temp:
        for name in ["random", "de", "ga", "nsga2", "slsqp", "lbfgsb", "trust-constr"]:
            p = template("convex" if name == "nsga2" else "sphere")
            p.budget = 120
            p.algorithm = Algorithm(name=name, population=16)
            for v in p.variables:
                v.initial = 3.0
            e = Engine(Path(temp) / f"{name}.sqlite")
            sid = e.create(p)["id"]
            start = time.perf_counter()
            e.run(sid)
            elapsed = time.perf_counter() - start
            es = e.evaluations(sid)
            s = e.get(sid)
            result["algorithms"][name] = {
                "requested_budget": p.budget,
                "calls": s["calls"],
                "state": s["state"],
                "termination": s["reason"],
                "seconds": elapsed,
                "calls_per_second": s["calls"] / elapsed,
                "evaluator_seconds": sum(r.duration for r in es),
                "feasible": sum(r.feasible for r in es),
                "best_first_normalized_objective": min(
                    (r.normalized[0] for r in es if r.feasible and r.status == "OK"), default=None
                ),
            }
            e.close()
        with TestClient(create_app(Path(temp) / "api.sqlite")) as c:
            times = []
            for _ in range(50):
                start = time.perf_counter()
                assert c.get("/api/health").status_code == 200
                times.append(time.perf_counter() - start)
            result["api_testclient_health"] = {
                "samples": len(times),
                "median_ms": 1000 * statistics.median(times),
                "max_ms": 1000 * max(times),
                "scope": "in-process ASGI, excludes TCP",
            }
    Path("docs/performance.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
