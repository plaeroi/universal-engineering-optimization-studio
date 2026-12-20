"""Local API; trusted registry only, conservative origin policy and bounded requests."""

from __future__ import annotations

import html
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, NoReturn, get_args

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ueos.analysis import compare, hypervolume, monte_carlo, morris, pareto, sensitivity
from ueos.contracts import Algorithm, Contract, Problem, Uncertainty
from ueos.engine import Engine
from ueos.evaluators import REGISTRY, template, validate_problem


class AnalysisRequest(Contract):
    candidate_id: int = 0
    method: str = "central"
    step: float = 1e-5
    trajectories: int = 10
    parameters: list[Uncertainty] = []
    samples: int = 100
    seed: int = 42
    probability: float = 0.95
    risk: float = 1


class BodyLimit:
    def __init__(self, app: Any):
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        # Buffer up to 1 MiB before handing off, including transfer-encoded requests.
        body = b""
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body += message.get("body", b"")
            if len(body) > 1_048_576:
                await JSONResponse({"detail": "request exceeds 1 MiB"}, status_code=413)(scope, receive, send)
                return
            if not message.get("more_body", False):
                break
        delivered = False

        async def replay() -> Any:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


def create_app(path: str | Path | None = None, port: int = 8765) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = Engine(path or os.getenv("UEOS_DB") or ".ueos/ueos.sqlite")
        yield
        app.state.engine.close()

    app = FastAPI(title="UEOS", version="0.1.0", lifespan=lifespan, docs_url=None, redoc_url=None)

    @app.get("/docs", response_class=HTMLResponse, include_in_schema=False)
    def local_reference() -> str:
        spec = app.openapi()
        rows = "".join(
            "<tr><td>"
            + html.escape(method.upper())
            + "</td><td>"
            + html.escape(path)
            + "</td><td>"
            + html.escape(operation.get("summary", ""))
            + "</td></tr>"
            for path, methods in spec["paths"].items()
            for method, operation in methods.items()
        )
        return (
            '<!doctype html><html lang="en"><meta charset="utf-8"><title>UEOS API reference</title>'
            "<style>body{background:#0c1521;color:#d6e7f2;font:14px system-ui;margin:40px}"
            "td{padding:12px;border-bottom:1px solid #345}a{color:#6dd}pre{white-space:pre-wrap}</style>"
            "<h1>UEOS 0.1.0 · Local API reference</h1><p>No external scripts or assets required. "
            '<a href="/openapi.json">Download OpenAPI 3 schema</a>.</p><table>' + rows + "</table>"
            "<details><summary>Full schema and request contracts</summary><pre>"
            + html.escape(json.dumps(spec, indent=2))
            + "</pre></details></html>"
        )

    allowed = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    ]
    allowed.extend([f"http://127.0.0.1:{port}", f"http://localhost:{port}"])
    app.add_middleware(
        CORSMiddleware, allow_origins=allowed, allow_methods=["GET", "POST"], allow_headers=["Content-Type"]
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
    app.add_middleware(BodyLimit)

    @app.middleware("http")
    async def origin_guard(request: Request, call_next: Any) -> Response:
        origin = request.headers.get("origin")
        if origin and origin not in allowed:
            return JSONResponse({"detail": "untrusted browser origin"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'"
        )
        return response

    @app.exception_handler(ValueError)
    async def invalid(request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.exception_handler(KeyError)
    async def missing(request: Request, exc: KeyError) -> JSONResponse:
        return JSONResponse({"detail": "resource not found"}, status_code=404)

    def engine() -> Engine:
        return app.state.engine

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "version": "0.1.0", "schema_version": "1.0"}

    @app.get("/api/evaluators")
    def evaluators() -> list[dict[str, Any]]:
        return [
            {
                "id": k,
                "version": v.version,
                "description": v.description,
                "parameters": v.parameters,
                "template": template(k).model_dump(),
            }
            for k, v in REGISTRY.items()
        ]

    @app.get("/api/evaluators/{name}")
    def evaluator(name: str) -> dict[str, Any]:
        if name not in REGISTRY:
            raise KeyError(name)
        return next(v for v in evaluators() if v["id"] == name)

    @app.get("/api/algorithms")
    def algorithms() -> dict[str, Any]:
        return {
            "names": get_args(Algorithm.model_fields["name"].annotation),
            "local_resume": "restart from best recorded feasible candidate",
            "de": "continuous DE/rand/1/bin; clipped bounds; constraint dominance",
            "nsga2": "nondominated sorting, crowding, tournament, "
            "arithmetic/uniform crossover, Gaussian/reset mutation",
        }

    @app.post("/api/problems/validate")
    def validate(p: Problem) -> dict[str, bool]:
        validate_problem(p)
        return {"valid": True}

    @app.post("/api/problems", status_code=201)
    def save_problem(p: Problem) -> dict[str, Any]:
        validate_problem(p)
        with engine().store.transaction() as db:
            db.execute(
                "INSERT INTO problems(id,body) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body",
                (p.id, p.model_dump_json()),
            )
        return p.model_dump()

    @app.get("/api/problems")
    def problems() -> list[dict[str, Any]]:
        with engine().store.lock:
            return [
                json.loads(r[0]) for r in engine().store.db.execute("SELECT body FROM problems ORDER BY id")
            ]

    @app.get("/api/studies")
    def studies() -> list[dict[str, Any]]:
        return engine().list()

    @app.post("/api/studies", status_code=201)
    def create(p: Problem) -> dict[str, Any]:
        return engine().create(p)

    @app.get("/api/studies/{sid}")
    def study(sid: str) -> dict[str, Any]:
        return engine().get(sid)

    @app.post("/api/studies/{sid}/{action}")
    def control(sid: str, action: str) -> dict[str, Any]:
        if action in ("start", "resume"):
            return engine().start(sid)
        if action in ("pause", "cancel"):
            return engine().control(sid, action)
        raise HTTPException(404, "unknown action")

    @app.get("/api/studies/{sid}/evaluations")
    def evaluations(
        sid: str, offset: int = Query(0, ge=0), limit: int = Query(5000, ge=1, le=10000)
    ) -> list[dict[str, Any]]:
        return [e.model_dump() for e in engine().evaluations(sid, offset, limit)]

    @app.get("/api/studies/{sid}/evaluations/{eid}")
    def candidate(sid: str, eid: int) -> dict[str, Any]:
        rows = engine().evaluations(sid, eid, 1)
        if not rows or rows[0].id != eid:
            raise KeyError(eid)
        return rows[0].model_dump()

    @app.get("/api/studies/{sid}/pareto")
    def front(sid: str) -> list[dict[str, Any]]:
        return [e.model_dump() for e in pareto(engine().evaluations(sid))]

    @app.get("/api/studies/{sid}/convergence")
    def convergence(sid: str) -> list[dict[str, Any]]:
        return engine().convergence(sid)

    @app.get("/api/studies/{sid}/events")
    def events(sid: str) -> list[dict[str, Any]]:
        return engine().events(sid)

    @app.get("/api/studies/{sid}/compare")
    def comparison(sid: str, a: int, b: int) -> dict[str, Any]:
        return compare(_candidate(sid, a), _candidate(sid, b))

    @app.get("/api/studies/{sid}/hypervolume")
    def volume(sid: str, reference: str, history: bool = False) -> dict[str, Any]:
        p = Problem.model_validate(engine().get(sid)["problem"])
        ref = json.loads(reference)
        if len(p.objectives) != 2:
            raise ValueError("two objectives required")
        if not isinstance(ref, list) or len(ref) != 2:
            raise ValueError("two reference coordinates required")
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in ref):
            raise ValueError("numeric reference coordinates required")
        transformed = [
            float(v) * (1 if o.direction == "min" else -1) for v, o in zip(ref, p.objectives, strict=True)
        ]
        es = engine().evaluations(sid)
        output: dict[str, Any] = {
            "value": hypervolume([e.normalized for e in pareto(es)], transformed),
            "reference_original": ref,
            "reference_minimization": transformed,
        }
        if history:
            records = []
            stride = max(1, len(es) // 100)
            calls = 0
            for i, e in enumerate(es):
                calls += e.calls
                if (i + 1) % stride and i != len(es) - 1:
                    continue
                try:
                    value = hypervolume([r.normalized for r in pareto(es[: i + 1])], transformed)
                    status = "OK"
                except ValueError:
                    value = None
                    status = "reference does not dominate this prefix front"
                records.append({"calls": calls, "value": value, "status": status})
            output["history"] = records
        return output

    def _candidate(sid: str, eid: int) -> Any:
        return next((e for e in engine().evaluations(sid) if e.id == eid), None) or _raise_missing()

    def _raise_missing() -> NoReturn:
        raise KeyError("candidate")

    # Register specific POST routes before the generic control route takes precedence.
    def analysis(sid: str, body: AnalysisRequest, kind: str) -> dict[str, Any]:
        p = Problem.model_validate(engine().get(sid)["problem"])
        x = _candidate(sid, body.candidate_id).candidate
        if kind == "sensitivity":
            return (
                morris(p, body.trajectories, body.seed)
                if body.method == "morris"
                else sensitivity(p, x, body.method, body.step)
            )
        return monte_carlo(
            p,
            x,
            [s.model_dump() for s in body.parameters],
            body.samples,
            body.seed,
            body.probability,
            body.risk,
        )

    @app.post("/api/studies/{sid}/analysis/sensitivity")
    def local_analysis(sid: str, body: AnalysisRequest) -> dict[str, Any]:
        return analysis(sid, body, "sensitivity")

    @app.post("/api/studies/{sid}/analysis/robustness")
    def robust_analysis(sid: str, body: AnalysisRequest) -> dict[str, Any]:
        return analysis(sid, body, "robustness")

    @app.get("/api/studies/{sid}/export")
    def export(sid: str, format: str = "json") -> Response:
        return Response(
            engine().export(sid, format),
            media_type="application/json" if format == "json" else "text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="ueos-results.'
                + ("json" if format == "json" else "csv")
                + '"'
            },
        )

    assets = Path(__file__).parent / "web"
    dev = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if assets.exists() or dev.exists():
        app.mount("/", StaticFiles(directory=assets if assets.exists() else dev, html=True))
    return app


def factory() -> FastAPI:
    return create_app()
