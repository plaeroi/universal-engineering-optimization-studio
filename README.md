# Universal Engineering Optimization Studio

Engineers comparing design alternatives can start with this **experimental preview**. Run constrained and multi-objective optimization studies with evaluation budgets, checkpoints and Pareto analysis.

[Release notes](RELEASE_NOTES.md) · [Wider ecosystem and tested integrations](ECOSYSTEM.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE)

## First run and checks

From a clean checkout with Python 3.14 in an activated virtual environment, run the following commands. Use a fresh working directory for examples that write results.

~~~shell
python -m pip install -e ".[dev]"
ueos example sphere --output sphere.json
ueos problems validate sphere.json
python -m pytest -q
~~~

Use trusted evaluators. Seeded studies support reproducibility within the documented environment. No global optimum is guaranteed.

**UEOS 0.1.0** is an independent, local-first optimization application: Python numerical engine, durable studies, REST API, SDK, CLI and React scientific workspace. MIT licensed. No commercial solver, cloud account or GPU required.

## Implemented

- Strict versioned problems; continuous/integer/categorical/boolean variables; minimize/maximize objectives; dimensional inequality/equality residuals and explicit tolerances/scales.
- Nine mathematical benchmarks and four illustrative engineering models in a trusted evaluator registry.
- Seeded random search, SLSQP, L-BFGS-B, trust-constr, DE/rand/1/bin, configurable GA and constraint-aware NSGA-II.
- Pareto ranks/crowding, exact 2D hypervolume, GD/IGD, candidate comparison, local finite differences, normalized sensitivity and Morris elementary effects.
- Seeded uniform/normal/truncated-normal Monte Carlo, Wilson failure intervals, sample-based robust objectives/chance feasibility and common random numbers.
- SQLite WAL persistence, migrations, exclusive ownership, transactional call reservations/results/checkpoints/events, cooperative controls and restart recovery.
- Dark scientific workspace with editable problems, Pareto/convergence, candidate inspection/comparison, parallel coordinates, sensitivity/uncertainty charts and variable-driven R3F geometry.
- JSON/CSV provenance exports and wheel/sdist packaging including the built UI.

See [numerical validation](docs/numerical-validation.md) and [known limitations](docs/limitations.md) for executed checks and remaining qualification. Configured CI is not evidence of checks on unexecuted platforms.

## Installation and launch

Use Python 3.11+ and Node 22.12+ (Node 24 tested), with compatible NumPy/SciPy wheels. Windows/Python 3.14.3 is the locally verified environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
cd frontend
npm ci
npm run build
cd ..
.\.venv\Scripts\ueos serve
```

Open **http://127.0.0.1:8765**. After installation/build, Windows users can run `START_UEOS.cmd`. On Linux/macOS use `.venv/bin/python` and `.venv/bin/ueos`. Production serves `frontend/dist` or wheel-bundled web assets. API reference `/docs` and schema `/openapi.json` work offline.

Development: run `npm run dev` in `frontend` with the backend on port 8765; open http://127.0.0.1:5173.

## CLI

```powershell
.\.venv\Scripts\ueos --version
.\.venv\Scripts\ueos doctor
.\.venv\Scripts\ueos evaluators list
.\.venv\Scripts\ueos algorithms list
.\.venv\Scripts\ueos example sphere --output sphere.json
.\.venv\Scripts\ueos problems validate sphere.json
.\.venv\Scripts\ueos studies create sphere.json
# Use the returned study ID:
.\.venv\Scripts\ueos studies run STUDY_ID
.\.venv\Scripts\ueos studies export STUDY_ID --output results.json
```

Global `--db PATH` precedes the command. Commands emit JSON except raw CSV exports/server logs. One engine owns a database at a time; use the server API/UI for live controls while it runs. CLI `run` blocks. See [CLI](docs/cli.md).

## Python SDK

```python
from ueos.sdk import Algorithm, Engine, template
problem = template("beam")
problem.algorithm = Algorithm(name="nsga2", population=24)
problem.budget = 240
engine = Engine(".ueos/my-study.sqlite")
try:
    study = engine.create(problem)
    engine.run(study["id"])
    print(engine.export(study["id"]))
finally:
    engine.close()
```

Run `python examples/run_study.py sphere` (also `quadratic`, `convex`, `beam`, `wing`, `thermal`, `electrical`) or `python examples/robust_beam.py`. JSON definitions live under `examples/`.

## Architecture and limits

`contracts → trusted evaluators → budgeted algorithms → engine + SQLite → API / SDK / CLI → React`.

No arbitrary expressions, user code uploads or automatic unit conversion. Plugins are explicit trusted Python registrations, with a factory defining supported variables/outputs/units. The API binds to localhost with host/origin validation and a1MiB body limit; it is not a remotely authenticated multi-user service.

Evolutionary resume preserves RNG/population/pending-generation state. SciPy local resume **restarts** from the best recorded feasible candidate. Controls/timeouts are cooperative; blocking trusted code cannot be force-killed. Call slots are reserved before evaluator entry; abrupt unknown outcomes consume reserved slots conservatively and remain FAILED. Partial robust interruptions retain sample records.

Feasibility is a numerical test, not physical validation. Budget exhaustion is not convergence; results are not labeled globally optimal. Engineering models are simplified. See [methodology](docs/scientific-methodology.md), [uncertainty](docs/uncertainty-and-robustness.md), [limitations](docs/limitations.md).

## Verify and package

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m ruff check src tests scripts examples
.\.venv\Scripts\python -m mypy src/ueos
cd frontend
npm test
npm run build
npx playwright install chromium
npm run e2e
cd ..
.\.venv\Scripts\python scripts/benchmark.py
.\.venv\Scripts\python scripts/package.py
```

Packages are written to ignored `dist/`. A sandbox temporary directory containing braces can trigger setuptools substitution errors; set process-local TEMP/TMP to a normal writable directory. No global settings need changing.

[Architecture](docs/architecture.md) · [API](docs/api.md) · [SDK](docs/sdk.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Roadmap](docs/roadmap.md)

## Public preview

Experimental local release. Release checks used Windows with Python 3.14. Other platforms depend on the tested configurations for each component. Benchmarks are illustrative. Optimizers cannot guarantee global optimality.

After installing development dependencies, run `python -m pytest` from the repository root. See [license](LICENSE), [contributing](CONTRIBUTING.md) and [security reporting](SECURITY.md).
