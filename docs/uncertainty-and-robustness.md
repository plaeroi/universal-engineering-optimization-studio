# Uncertainty and robustness

Environmental parameters are distinct from design variables: beam load[N], wing density[kg/m³], thermal heat[W], electrical voltage[V]. Independent uniform/normal/SciPy truncated-normal marginals are supported; correlated distributions are not.

Monte Carlo reports seed/count, original-unit samples, mean, sample SD(n−1), quantiles[.05,.5,.95], mean standard error, failure fraction and plug-in binomial standard error. Failed evaluations count as failures; objective summaries use successful samples and state valid count. Endpoint plug-in errors may be0; a95%Wilson failure interval is also reported.

Empirical chance feasibility tests observed joint success fraction against probability threshold. Confidence-qualified feasibility separately uses the Wilson upper failure bound. Neither guarantees the true probability or physical model. Multiple constraints share one joint failure event.

Robust objectives: expected value; mean+risk·SD(min) or mean−risk·SD(max); worst observed sample(max for minimization, min for maximization). Observed worst is not guaranteed worst. All candidates share environmental seed/draws(common random numbers), reducing comparison noise without proving accuracy.

Budgets count physical model calls: samples per robust candidate multiply cost. A remainder smaller than a full candidate is unused. Slots are reserved before calls; cooperative controls are checked between samples. Interrupted partial candidates remain FAILED with samples and actual charges; unknown crash outcomes consume reserved slots conservatively. Resume after partial batches does not claim equality to an uninterrupted batch. Use derivative-free algorithms for robust studies.

Analysis endpoints make additional calls outside the optimization budget. UI Monte Carlo exposes one uniform parameter; richer distributions and robust study definitions use JSON/API/SDK. No Sobol claim is attached to Morris or correlations.
