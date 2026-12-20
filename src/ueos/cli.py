"""JSON-first local command line."""

from __future__ import annotations

import argparse
import json
import platform
import sys
from pathlib import Path
from typing import Any

from ueos import __version__
from ueos.contracts import Problem
from ueos.engine import Engine
from ueos.evaluators import REGISTRY, template, validate_problem


def main() -> int:
    parser = argparse.ArgumentParser(prog="ueos")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--db", default=".ueos/ueos.sqlite")
    sub = parser.add_subparsers(dest="group", required=True)
    sub.add_parser("doctor")
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    for group in ("evaluators", "algorithms"):
        s = sub.add_parser(group)
        s.add_argument("action", choices=["list"])
    ex = sub.add_parser("example")
    ex.add_argument("name")
    ex.add_argument("--output")
    problems = sub.add_parser("problems")
    problems.add_argument("action", choices=["validate"])
    problems.add_argument("file")
    studies = sub.add_parser("studies")
    studies.add_argument(
        "action", choices=["create", "run", "status", "cancel", "resume", "results", "export", "list"]
    )
    studies.add_argument("target", nargs="?")
    studies.add_argument("--format", choices=["json", "csv"], default="json")
    studies.add_argument("--output")
    args = parser.parse_args()
    try:
        result: Any = None
        if args.group == "serve":
            import uvicorn

            from ueos.api import create_app

            uvicorn.run(create_app(args.db, port=args.port), host="127.0.0.1", port=args.port)
            return 0
        if args.group == "doctor":
            from importlib.metadata import version

            result = {
                "ueos": __version__,
                "python": platform.python_version(),
                "platform": platform.platform(),
                "dependencies": {p: version(p) for p in ("numpy", "scipy", "pydantic", "fastapi", "uvicorn")},
                "local_database": str(Path(args.db).resolve()),
            }
        elif args.group == "evaluators":
            result = list(REGISTRY)
        elif args.group == "algorithms":
            result = ["random", "slsqp", "lbfgsb", "trust-constr", "de", "ga", "nsga2"]
        elif args.group == "example":
            result = template(args.name).model_dump()
            if args.output:
                Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
        elif args.group == "problems":
            p = Problem.model_validate_json(Path(args.file).read_text(encoding="utf-8"))
            validate_problem(p)
            result = {"valid": True}
        else:
            e = Engine(args.db)
            try:
                action = args.action
                sid = args.target
                if action == "list":
                    result = e.list()
                elif not sid:
                    raise ValueError("target required")
                elif action == "create":
                    result = e.create(Problem.model_validate_json(Path(sid).read_text(encoding="utf-8")))
                elif action in ("run", "resume"):
                    result = e.run(sid)
                elif action == "status":
                    result = e.get(sid)
                elif action == "cancel":
                    result = e.control(sid, "cancel")
                elif action == "results":
                    result = [r.model_dump() for r in e.evaluations(sid)]
                else:
                    data = e.export(sid, args.format)
                    if args.output:
                        Path(args.output).write_text(data, encoding="utf-8")
                        result = {"output": args.output}
                    else:
                        print(data)
                        return 0
            finally:
                e.close()
        print(json.dumps(result, allow_nan=False, indent=2))
        return 0
    except (ValueError, KeyError, OSError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
