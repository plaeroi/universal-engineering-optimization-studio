# Architecture

Package `ueos`, distribution `universal-engineering-optimization-studio`. Pydanticv2 contracts use closed fields, strict scalar types, finite numbers and schema_version1.0. Future versions fail validation.

`evaluators.py` accepts a typed candidate, Context(seed/evaluation_id/environmental parameters), and JSON metadata. A registration includes factory, version, description and uncertain-parameter IDs. The engine validates identities, types and units against that factory. Plugins are trusted in-process Python; no external solver is mandatory.

`algorithms.py` separates serial ask/tell evolution from SciPy callback algorithms. `analysis.py` owns feasibility/Pareto metrics and sensitivity/uncertainty. The engine snapshots problems, permits one study worker, and atomically records reservations and completed evaluations/checkpoints. A file lease prevents competing database owners.

SQLite schema1 stores problems, studies, evaluations, events and exports. Migration0→1 is transactional; future versions are rejected. WAL/synchronous FULL is enabled. JSON checkpoints include problem hash, evaluator version, elapsed time, RNG, population, pending generation, count and termination state. Best/Pareto results derive from durable records.

FastAPI shares the engine with SDK/CLI. React uses component state for records and Zustand for navigation/selection; request generation guards prevent cross-study response races. Recharts draws actual data; R3F uses local lighting and bounded pixel ratio. Geometry has no role in physical evaluation.

Future ecosystem adapters should exchange existing versioned Problem/export contracts and implement trusted evaluators with explicit units/version/failure semantics. No unrelated ecosystem API is invented or required.
