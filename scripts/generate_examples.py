"""Refresh runnable versioned definitions from the registered analytical models."""

from pathlib import Path

from ueos.sdk import Algorithm, template

groups = {
    "analytical": ["sphere", "quadratic", "convex", "zdt1", "zdt2", "zdt3"],
    "aerospace": ["wing"],
    "structural": ["beam"],
    "thermal": ["thermal"],
    "electrical": ["electrical"],
}
for group, names in groups.items():
    directory = Path("examples") / group
    directory.mkdir(parents=True, exist_ok=True)
    for name in names:
        p = template(name)
        p.algorithm = Algorithm(name="nsga2" if len(p.objectives) > 1 else "slsqp")
        (directory / f"{name}.json").write_text(p.model_dump_json(indent=2), encoding="utf-8")
