# Reproducibility

Keep schema1.0JSON exports, evaluator implementation/version, dependency locks and seed. Exports contain full problem/candidates, original/normalized objectives, residuals/violations, statuses/errors/calls/duration/diagnostics, events/Pareto IDs and runtime versions. Durations/timestamps vary; byte equality is not numerical replay.

Evolutionary checkpoints preserve RNG, parents, partial children, pending candidate, call count, generation and stagnation state. SHA256 problem hash/evaluator version are checked. Result and updated checkpoint are atomic. No pickle is used.

Durable call reservation precedes evaluator entry. Hard interruption leaves an unknown FAILED result with consumed slots; restore tells that failure to the pending optimizer and advances without retry. Nominal cooperative pause at complete boundaries replays the numerical stream in the same environment; partial stochastic interruption differs from a completed batch.

SciPy local resume restarts from the best recorded feasible candidate and remaining budget, or initial candidate if none is feasible. It does not serialize line searches/Hessians. Elapsed runtime is checkpointed; runtime after the last snapshot at a crash is unknown.

One process owns a database. Restart turns RUNNING/PAUSING/QUEUED into PAUSED and CANCELLING into CANCELLED, records recovery and never automatically starts work. Arbitrary cross-platform bitwise reproducibility and stateful external evaluator replay are not guaranteed.

If storage refuses both the result write and failure event, the worker stops and exposes a FAILED status in memory with an explicit durability note, while logging the error. The durable reservation remains FAILED/unknown. An unwritable database cannot durably accept its own failure event; after restart, recovery uses the last persisted boundary rather than claiming that volatile failure metadata survived.
