# Limitations

- Analytical engineering models are approximations, not CAD/CFD/FEA/electronic sign-off. Inputs/constants are illustrative. Units are strict, never automatically converted.
- No optimizer globally certifies results. Local convergence and budget termination differ.
- DE/local support continuous variables only; local requires one objective; L-BFGS-B bounds only. Robust local solvers are rejected.
- Hypervolume2D only; explicit reference required. GD/IGD need independent reference sets, no automatic scaling. ZDT demos have3variables.
- Finite-difference sensitivity is continuous only; constant-bound derivatives/zero-objective elasticity are null. Morris is initial4-level elementary effects, not Sobol.
- Uncertainty marginals independent; no correlation/reliability guarantee. Chance estimates are joint sample-based; worst observed is not guaranteed. UI supports one uniform environmental parameter; API/SDK support richer definitions.
- One study worker/one database owner. Controls/timeouts cooperative at model-call boundaries. Blocking trusted code cannot be killed.
- Unknown crash calls conservatively consume reserved slots. Local resume restarts; partial robust interruption differs from a completed batch.
- UI fetches first10000records, table shows latest100of those, parallel coordinates latest1000. Exports retain all. Larger datasets need virtualization qualification.
- Three-objective scatter supports plugins; included models have at most2objectives. Exhaustive GPU/platform qualification remains.
- No mandatory/implemented remote ecosystem adapters, solver upload, remote authentication, distributed workers, correlated Sobol or automatic CAD validation.
- CI matrix is configured; only executed platforms are PASS. External security audit and long-duration stress qualification remain.
