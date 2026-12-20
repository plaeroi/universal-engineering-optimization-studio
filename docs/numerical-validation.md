# Numerical validation

Literal references: Sphere = 25 at (3,4), Rosenbrock/Rastrigin/Ackley = 0 at known points, quadratic = 0 at (1,2), convex = (1,1), ZDT1 = (.25,.5), ZDT2 = (.5,.75), and a ZDT3 curve value. The ZDT3 curve check does not label all points efficient.

Engineering: beam 39.25 kg / .0004 m / 12 MPa; thermal 125.05°C at area .1 m² and thickness .01 m; RC error from 1/(2π·.001); wing span √160 m and lift 15312.5 N.

Pareto tests cover trade-offs, ties, duplicates, constraint precedence, exhaustive transitivity on a 3×3 grid and tournament crowding. Hypervolume for [(1,3),(2,2)] relative to (4,4) = 5 (rectangles 3+4 minus overlap 2). An early incorrect expected value of 6 was corrected by this independent calculation.

Sphere sensitivities are 6 and 8 at (3,4), including one-sided bound checks. A 1,000-sample seeded beam test checks mean deflection ≈ .0004 m, identical replay, and Wilson uncertainty for zero observed failures.

Algorithm tests cover budgets of 1, 7 and 31, partial-generation restore, mixed types, three local solvers and convex NSGA-II coverage. Three 1,600-evaluation NSGA-II runs are checked against formula-only ZDT1/2/3 reference sets independently filtered without production ranking; GD and IGD must each be below .2. Recovery tests cover unknown reservations and evaluator versions. FINAL_REPORT.md records counts/platform scope; performance.json contains actual local runs.
