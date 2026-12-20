"""Run any included analytical model without a server or commercial solver.

python examples/run_study.py beam
python examples/run_study.py sphere
python examples/run_study.py quadratic
python examples/run_study.py convex
python examples/run_study.py wing
python examples/run_study.py thermal
python examples/run_study.py electrical
"""

import sys
from pathlib import Path

from ueos.sdk import Algorithm, Engine, template

name = sys.argv[1] if len(sys.argv) > 1 else "sphere"
p = template(name)
p.algorithm = Algorithm(name="nsga2" if len(p.objectives) > 1 else "slsqp")
p.budget = 160
engine = Engine(".ueos/examples.sqlite")
try:
    s = engine.create(p)
    sid = s["id"]
    print(engine.run(sid))
    output = Path(".ueos") / f"{name}-{sid}.json"
    output.write_text(engine.export(sid), encoding="utf-8")
    print(f"Export: {output}")
finally:
    engine.close()
