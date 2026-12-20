"""One authoritative lifecycle and one serial local study worker per database owner."""

from __future__ import annotations

import builtins
import csv
import hashlib
import io
import json
import logging
import platform
import threading
import time
import uuid
from importlib.metadata import version
from pathlib import Path
from typing import Any

from ueos.algorithms import Optimizer, StopOptimization, local_optimize
from ueos.analysis import pareto, samples, summarize
from ueos.contracts import Evaluation, Problem
from ueos.evaluators import REGISTRY, evaluate, validate_problem
from ueos.persistence import Store, dumps

TRANSITIONS = {
    "CREATED": {"VALIDATED", "FAILED"},
    "VALIDATED": {"QUEUED", "CANCELLED"},
    "QUEUED": {"RUNNING", "PAUSED", "CANCELLED", "FAILED"},
    "RUNNING": {"PAUSING", "CANCELLING", "COMPLETED", "FAILED"},
    "PAUSING": {"PAUSED", "CANCELLING", "FAILED"},
    "PAUSED": {"QUEUED", "CANCELLED", "FAILED"},
    "CANCELLING": {"CANCELLED", "FAILED"},
    "CANCELLED": set(),
    "COMPLETED": set(),
    "FAILED": set(),
}


class Engine:
    def __init__(self, path: str | Path = ".ueos/ueos.sqlite"):
        self.store = Store(path)
        self.guard = threading.RLock()
        self.worker: threading.Thread | None = None
        self.active: str | None = None
        self._volatile_failures: dict[str, str] = {}
        # A separate process must not share this engine database while it is live.
        with self.store.transaction() as db:
            rows = db.execute(
                "SELECT id,state FROM studies WHERE state IN ('RUNNING','PAUSING','CANCELLING','QUEUED')"
            ).fetchall()
            for row in rows:
                state = "CANCELLED" if row["state"] == "CANCELLING" else "PAUSED"
                db.execute(
                    "UPDATE studies SET state=?,reason=?,updated=? WHERE id=?",
                    (state, "recovered_after_interruption", time.time(), row["id"]),
                )
                self.store.event(db, row["id"], state, "Recovered durable evaluation boundary")

    def _transition(self, sid: str, target: str, reason: str | None = None) -> None:
        with self.store.transaction() as db:
            row = db.execute("SELECT state FROM studies WHERE id=?", (sid,)).fetchone()
            if row is None:
                raise KeyError(sid)
            if row["state"] == target:
                return
            if target not in TRANSITIONS[row["state"]]:
                raise ValueError(f"illegal transition {row['state']} → {target}")
            db.execute(
                "UPDATE studies SET state=?,reason=?,updated=? WHERE id=?", (target, reason, time.time(), sid)
            )
            self.store.event(db, sid, target, reason)

    def create(self, problem: Problem) -> dict[str, Any]:
        # Snapshot model to prevent caller mutation during execution.
        p = Problem.model_validate_json(problem.model_dump_json())
        validate_problem(p)
        sid = uuid.uuid4().hex
        now = time.time()
        with self.store.transaction() as db:
            db.execute(
                "INSERT INTO studies(id,problem,state,created,updated) VALUES(?,?,?,?,?)",
                (sid, p.model_dump_json(), "CREATED", now, now),
            )
            self.store.event(db, sid, "CREATED")
        self._transition(sid, "VALIDATED")
        return self.get(sid)

    def get(self, sid: str) -> dict[str, Any]:
        result = self.store.get(sid, checkpoint=False)
        result.pop("checkpoint")
        if sid in self._volatile_failures:
            result.update(
                state="FAILED",
                reason=self._volatile_failures[sid],
                durability="Failure status is in memory; database could not accept the failure event.",
            )
        return result

    def list(self) -> builtins.list[dict[str, Any]]:
        with self.store.lock:
            ids = [r[0] for r in self.store.db.execute("SELECT id FROM studies ORDER BY created DESC")]
        return [self.get(sid) for sid in ids]

    def evaluations(self, sid: str, offset: int = 0, limit: int = 100000) -> builtins.list[Evaluation]:
        self.get(sid)
        if offset < 0 or not 1 <= limit <= 100000:
            raise ValueError("invalid pagination")
        with self.store.lock:
            rows = self.store.db.execute(
                "SELECT body FROM evaluations WHERE study=? ORDER BY id LIMIT ? OFFSET ?",
                (sid, limit, offset),
            ).fetchall()
        return [Evaluation.model_validate_json(row[0]) for row in rows]

    def events(self, sid: str) -> builtins.list[dict[str, Any]]:
        self.get(sid)
        with self.store.lock:
            return [
                dict(r)
                for r in self.store.db.execute("SELECT * FROM events WHERE study=? ORDER BY id", (sid,))
            ]

    def start(self, sid: str) -> dict[str, Any]:
        with self.guard:
            if self.worker and self.worker.is_alive():
                if self.active == sid:
                    return self.get(sid)
                raise ValueError("one study at a time; wait or pause the active study")
            self._transition(sid, "QUEUED")
            self.active = sid
            self.worker = threading.Thread(target=self._execute, args=(sid,), name="ueos-study", daemon=False)
            self.worker.start()
        return self.get(sid)

    def run(self, sid: str) -> dict[str, Any]:
        self.start(sid)
        self.wait(sid)
        return self.get(sid)

    def wait(self, sid: str, timeout: float | None = None) -> None:
        if self.active == sid and self.worker:
            self.worker.join(timeout)

    def control(self, sid: str, action: str) -> dict[str, Any]:
        with self.guard:
            state = self.get(sid)["state"]
            if action == "pause":
                if state in ("PAUSED", "PAUSING"):
                    return self.get(sid)
                self._transition(sid, "PAUSED" if state == "QUEUED" else "PAUSING")
            elif action == "cancel":
                if state in ("CANCELLED", "CANCELLING"):
                    return self.get(sid)
                self._transition(sid, "CANCELLING" if state in ("RUNNING", "PAUSING") else "CANCELLED")
            else:
                raise ValueError("unknown control")
        return self.get(sid)

    def _record(self, sid: str, e: Evaluation, checkpoint: dict[str, Any] | None) -> None:
        with self.store.transaction() as db:
            row = db.execute("SELECT body FROM evaluations WHERE study=? AND id=?", (sid, e.id)).fetchone()
            if row is None:
                raise ValueError("missing call reservation")
            reserved = json.loads(row["body"])["calls"]
            db.execute(
                "UPDATE evaluations SET body=? WHERE study=? AND id=?", (e.model_dump_json(), sid, e.id)
            )
            db.execute(
                "UPDATE studies SET calls=calls-?+?,checkpoint=?,updated=? WHERE id=?",
                (reserved, e.calls, dumps(checkpoint) if checkpoint else None, time.time(), sid),
            )

    def reserve(self, sid: str, pending: Evaluation, checkpoint: dict[str, Any] | None) -> None:
        """Durably consume call slots before entering trusted evaluator code.

        An interrupted reservation is retained as FAILED with unknown outcome and never retried.
        This conservatively bounds calls even if the process dies during an evaluation.
        """
        with self.store.transaction() as db:
            row = db.execute("SELECT calls,problem FROM studies WHERE id=?", (sid,)).fetchone()
            if row is None:
                raise KeyError(sid)
            if row["calls"] + pending.calls > json.loads(row["problem"])["budget"]:
                raise StopOptimization
            db.execute(
                "INSERT INTO evaluations(study,id,body) VALUES(?,?,?)",
                (sid, pending.id, pending.model_dump_json()),
            )
            db.execute(
                "UPDATE studies SET calls=calls+?,checkpoint=?,updated=? WHERE id=?",
                (pending.calls, dumps(checkpoint) if checkpoint else None, time.time(), sid),
            )

    def _execute(self, sid: str) -> None:
        try:
            # Guard prevents queued cancellation from racing the RUNNING transition.
            with self.guard:
                if self.get(sid)["state"] != "QUEUED":
                    return
                self._transition(sid, "RUNNING")
            record = self.store.get(sid)
            p = Problem.model_validate(record["problem"])
            start = time.monotonic()
            checkpoint = record["checkpoint"]
            current_version = REGISTRY[p.evaluator].version
            if checkpoint and checkpoint.get("evaluator_version", current_version) != current_version:
                raise ValueError("checkpoint evaluator version mismatch")
            elapsed = checkpoint.get("elapsed", 0.0) if checkpoint else 0.0
            opt = (
                Optimizer(p, checkpoint)
                if p.algorithm.name not in ("slsqp", "lbfgsb", "trust-constr")
                else None
            )
            used = record["calls"]
            index = len(self.evaluations(sid))
            reason = "evaluation_budget"
            if opt and opt.pending is not None:
                interrupted = self.evaluations(sid)[-1]
                if interrupted.candidate != opt.pending or interrupted.status != "FAILED":
                    raise ValueError("inconsistent reserved evaluation checkpoint")
                opt.tell(interrupted)

            def snapshot() -> dict[str, Any]:
                return {
                    **(opt.checkpoint() if opt else {}),
                    "elapsed": elapsed + time.monotonic() - start,
                    "evaluator_version": current_version,
                }

            def stopped() -> bool:
                return (
                    self.get(sid)["state"] != "RUNNING"
                    or elapsed + time.monotonic() - start >= p.termination.seconds
                )

            def call(x: dict[str, Any]) -> Evaluation:
                nonlocal used, index
                cost = p.robust.samples if p.robust else 1
                if stopped() or used + cost > p.budget:
                    raise StopOptimization
                self.reserve(
                    sid,
                    Evaluation(
                        id=index,
                        candidate=x,
                        status="FAILED",
                        calls=cost,
                        error="Interrupted evaluation; outcome unknown; reserved slots consumed",
                    ),
                    snapshot(),
                )
                if p.robust:
                    rr = p.robust
                    draws = samples(p, rr.parameters, rr.samples, rr.seed)
                    subs: builtins.list[Evaluation] = []
                    for d in draws:
                        if subs and stopped():
                            break
                        subs.append(evaluate(p, x, index, d))
                    stats = summarize(subs, p, rr.seed, rr.probability, rr.risk)
                    e = subs[0].model_copy(deep=True)
                    interrupted = len(subs) < cost
                    e.calls = len(subs)
                    e.duration = sum(s.duration for s in subs)
                    e.diagnostics = {
                        "robustness": stats,
                        "samples": [s.model_dump() for s in subs],
                        "common_random_numbers": True,
                    }
                    if interrupted or any(s.status != "OK" for s in subs):
                        e.status = "FAILED"
                        e.feasible = False
                        e.error = (
                            "interrupted partial robust candidate"
                            if interrupted
                            else "one or more robust samples failed"
                        )
                    else:
                        key = {"mean": "mean", "mean_std": "mean_std", "observed_worst": "observed_worst"}[
                            rr.formulation
                        ]
                        e.objectives = {o.id: stats["objectives"][o.id][key] for o in p.objectives}
                        e.normalized = [
                            e.objectives[o.id] * (1 if o.direction == "min" else -1) for o in p.objectives
                        ]
                        e.residuals = {
                            c.id: max(
                                abs(s.residuals[c.id]) if c.kind == "equality" else s.residuals[c.id]
                                for s in subs
                            )
                            for c in p.constraints
                        }
                        e.feasible = stats["empirical_chance_feasible"]
                        e.violation = max(0.0, stats["failure_probability"] - (1 - rr.probability))
                        e.violations = {"empirical_chance": e.violation}
                else:
                    e = evaluate(p, x, index)
                if opt:
                    opt.tell(e)
                self._record(sid, e, snapshot())
                used += e.calls
                index += 1
                if p.robust and len(subs) < cost:
                    raise StopOptimization
                if e.status != "OK":
                    raise ValueError(e.error)
                return e

            if opt:
                while not stopped():
                    if used + (p.robust.samples if p.robust else 1) > p.budget:
                        break
                    x = opt.ask()
                    if x is None:
                        reason = opt.reason or reason
                        break
                    call(x)
            else:
                previous = self.evaluations(sid)
                feasible = [e for e in previous if e.feasible and e.status == "OK"]
                initial = min(feasible, key=lambda e: e.normalized[0]).candidate if feasible else None
                reason = local_optimize(p, call, stopped, initial)
            with self.guard:
                state = self.get(sid)["state"]
                if state == "PAUSING":
                    self._transition(sid, "PAUSED", "user_pause")
                elif state == "CANCELLING":
                    self._transition(sid, "CANCELLED", "user_cancel")
                elif state == "RUNNING":
                    if elapsed + time.monotonic() - start >= p.termination.seconds:
                        reason = "time_budget"
                    self._transition(sid, "COMPLETED", reason)
        except StopOptimization:
            try:
                with self.guard:
                    state = self.get(sid)["state"]
                    self._transition(
                        sid,
                        {"PAUSING": "PAUSED", "CANCELLING": "CANCELLED"}.get(state, "COMPLETED"),
                        "time_or_evaluation_budget",
                    )
            except Exception as error:
                self._fail(sid, error)
        except Exception as e:
            self._fail(sid, e)

    def _fail(self, sid: str, error: Exception) -> None:
        try:
            self._transition(sid, "FAILED", f"{type(error).__name__}: {error}")
        except Exception as storage_error:
            reason = (
                f"Persistence failure: {type(error).__name__}: {error}; failure event write: {storage_error}"
            )
            self._volatile_failures[sid] = reason
            logging.getLogger(__name__).error("Study %s stopped: %s", sid, reason)

    def convergence(self, sid: str) -> builtins.list[dict[str, Any]]:
        es = self.evaluations(sid)
        p = Problem.model_validate(self.get(sid)["problem"])
        best = None
        out = []
        feasible = 0
        calls = 0
        for i, e in enumerate(es):
            calls += e.calls
            feasible += int(e.status == "OK" and e.feasible)
            if e.status == "OK" and e.feasible and len(p.objectives) == 1:
                if best is None or e.normalized[0] < best.normalized[0]:
                    best = e
            out.append(
                {
                    "evaluation": i + 1,
                    "calls": calls,
                    "best": best.objectives[p.objectives[0].id] if best else None,
                    "violation": e.violation if e.status == "OK" else None,
                    "feasible_fraction": feasible / (i + 1),
                }
            )
        return out

    def export(self, sid: str, format: str = "json") -> str:
        s = self.get(sid)
        es = self.evaluations(sid)
        if format == "json":
            result = json.dumps(
                {
                    "schema_version": "1.0",
                    "study": s,
                    "evaluations": [e.model_dump() for e in es],
                    "pareto_ids": [e.id for e in pareto(es)],
                    "events": self.events(sid),
                    "provenance": {
                        "ueos": "0.1.0",
                        "python": platform.python_version(),
                        "platform": platform.platform(),
                        "dependencies": {k: version(k) for k in ("numpy", "scipy", "pydantic", "fastapi")},
                        "evaluator_version": REGISTRY[s["problem"]["evaluator"]].version,
                        "reproducibility": "Same algorithm/evaluator/runtime; "
                        "no cross-platform bitwise guarantee.",
                    },
                },
                allow_nan=False,
                indent=2,
            )
        elif format == "csv":
            output = io.StringIO()
            writer = csv.writer(output)
            p = Problem.model_validate(s["problem"])
            keys = (
                [f"variable:{v.id}" for v in p.variables]
                + [f"objective:{o.id}" for o in p.objectives]
                + [f"residual:{c.id}" for c in p.constraints]
            )
            writer.writerow(["evaluation", "status", "feasible", "calls", *keys])
            for e in es:
                values = (
                    {f"variable:{k}": v for k, v in e.candidate.items()}
                    | {f"objective:{k}": v for k, v in e.objectives.items()}
                    | {f"residual:{k}": v for k, v in e.residuals.items()}
                )

                def safe(v: Any) -> Any:
                    return (
                        "'" + v
                        if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r"))
                        else v
                    )

                writer.writerow(
                    [e.id, e.status, e.feasible, e.calls, *[safe(values.get(k, "")) for k in keys]]
                )
            result = output.getvalue()
        else:
            raise ValueError("export format must be json or csv")
        with self.store.transaction() as db:
            db.execute(
                "INSERT INTO exports(study,at,format,sha256) VALUES(?,?,?,?)",
                (sid, time.time(), format, hashlib.sha256(result.encode()).hexdigest()),
            )
        return result

    def close(self) -> None:
        with self.guard:
            if self.worker and self.worker.is_alive() and self.active:
                state = self.get(self.active)["state"]
                if state in ("QUEUED", "RUNNING"):
                    self.control(self.active, "pause")
        if self.worker and self.worker.is_alive():
            self.worker.join()
        self.store.close()
