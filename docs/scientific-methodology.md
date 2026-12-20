# Scientific methodology

Ranking uses minimization-space vectors: maximization signs are negated, original values/units preserved. There is no implicit weighted multi-objective score or unit conversion. Inequality g<=tolerance; equality abs(h)<=tolerance. Violation=max(0,residual_measure−tolerance)/positive scale; aggregate sums dimensionless violations. Bounds are checked before evaluator entry.

## Mathematical models

Sphere=sum x²; Rosenbrock=sum[100(x(i+1)−x(i)²)²+(1−x(i))²]; Rastrigin=10n+sum[x²−10cos(2πx)]; Ackley uses mean-square radius/mean cosine. Defaults are2variables on[-5,5]. Sphere/Rastrigin/Ackley have reference0at origin; Rosenbrock0at(1,1). These reference properties do not certify optimizer outputs.

Quadratic=(x1−1)²+(x2−2)² with x1+x2−3<=0; reference(1,2) gives0on the boundary. Convex objectives x²,(x−2)² have efficient designs x∈[0,2].

ZDT1/2/3 use **3-variable demonstrations**, not the commonly benchmarked30-dimensional instances. x∈[0,1]; f1=x1; g=1+9mean(x2..xn); f2=g·h. ZDT1 h=1−sqrt(f1/g); ZDT2 h=1−(f1/g)²; ZDT3 subtracts(f1/g)sin(10πf1). ZDT1/2 reference fronts have g=1. ZDT3's front is disconnected: not every g=1point is nondominated.

## Engineering models (SI inputs)

Beam:1m rectangular cantilever, tip load1000N; E200GPa, density7850kg/m³, illustrative allowable stress250MPa, tip-deflection limit.005m. I=bh³/12, stress=6FL/(bh²), deflection=FL³/(3EI), mass=ρbhL. b=.05m/h=.1m gives39.25kg,12MPa,.0004m. Linear elastic small-deflection Euler–Bernoulli excludes shear, buckling, fatigue and connection compliance.

Wing:q=.5ρV²,V50m/s,ρ1.225kg/m³; lift=qSCL; drag=qS[.02+CL²/(π·.8·AR)]. Span=sqrt(SAR), lift requirement15000N, span limit20m, CL limit1.2. Mass proxy=4Ssqrt(AR/8), with illustrative4kg/m²areal coefficient. Not validated structural mass, CFD, stall prediction or flightworthiness. Separate speed-dependent stall analysis is not implemented.

Thermal:T=25°C+Q[t/(kA)+1/(hA)],Q100W,k200W/mK,h10W/m²K; mass=2700kg/m³·A·t; limit100°C. Steady1D conduction plus uniform convection; excludes radiation/contact resistance. Schematic viewport fins do not add area to this formula.

Electrical:ideal unloaded RC cutoff=1/(2πRC), target160Hz; minimize absolute error and V²/Rpower proxy at5V,limit.25W. DC resistor loading is illustrative and not actual dissipation for every RC topology. Excludes ESR/loading/parasitics/tolerance.

Constants are illustrative declared inputs, not material qualification. Registered uncertainty changes load/density/heat/voltage only; negative environmental samples fail explicitly.

References: [ZDT definitions, pymoo](https://www.pymoo.org/problems/multi/zdt.html); [Deb et al.2002 NSGA-II](https://web.njit.edu/~horacio/Math451H/download/2002-6-2-DEB-NSGA-II.pdf); [ABB beam design tables](https://library.e.abb.com/public/0def9a2314cf4e939bdb6a65e35abd05/TDS000768.pdf). Tests use independent literal references.
