# Algorithms

Random search evaluates the initial candidate, then continuous uniform/inclusive integer/discrete categorical/boolean draws from a seeded NumPy generator.

DE is deferred-update DE/rand/1/bin:3distinct parents excluding target, configurable differential weight/crossover, forced crossover coordinate, clipped bounds, constraint-dominant survival. Continuous only. Initialization/final partial generation obey budget.

GA uses binary tournaments, arithmetic numeric/uniform discrete crossover, Gaussian numeric/reset discrete mutation, clipping/rounding and explicit elitism. Constraint dominance is default. Optional GA penalty selection adds exposed weight·normalized violation to the first normalized objective; weight has objective units per normalized violation and affects search. DE/NSGA-II use constraint dominance.

NSGA-II uses nondominated sorting, global rank/crowding tournaments, parent+offspring elitist survival and crowding truncation. Feasible precedes infeasible; lower aggregate violation orders infeasible candidates; exact dominance orders feasible ones. Duplicate vectors remain separate designs; IDs break ties deterministically. Constant axes are ignored for crowding. Operators are arithmetic/uniform crossover and Gaussian/reset mutation, not claimed SBX/polynomial mutation.

SciPy SLSQP/L-BFGS-B/trust-constr use numerical finite differences (default two-point approximation), bounds, explicit tolerances and solver messages. SLSQP/trust-constr use tolerance-band scaled residual inequalities, including absolute equality residuals; these bands may be nonsmooth. L-BFGS-B supports bounds only. Local methods require continuous single-objective nominal problems. Robust local optimization is rejected because empirical chance criteria are discontinuous.

Reasons distinguish evaluation/generation/time budget, optional single-objective stagnation, solver convergence/stop, pause/cancel and numerical failure. COMPLETED is a lifecycle state; the reason determines whether convergence was reported. No global optimality claim is made.
