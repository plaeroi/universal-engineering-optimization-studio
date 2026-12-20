# SDK

`ueos.sdk` exports typed Problem,Variable,Objective,Constraint,Algorithm,Robust,Uncertainty,Engine,template,REGISTRY,register. Same contracts/engine as API.

`template(name)` provides a validated model definition. Configure budget/seed/algorithm/supported bounds. `Engine.create` snapshots; `run` blocks; `start` uses one worker; `wait` joins; `control(id,'pause'/'cancel')` cooperates. get/list/evaluations/events/convergence/export inspect durable data. Always close in finally. Another engine on its live database is rejected.

`ueos.analysis` exposes pareto,ranks,crowding,hypervolume,distance_metrics,compare,sensitivity,morris,monte_carlo. Hypervolume requires minimization-space points/reference; transform both for maximization. GD/IGD are mean nearest Euclidean distances with no implicit scaling. Scale units explicitly if desired.

Plugin:define factory returning Problem, plus `function(candidate,context,metadata)->(objectives,residuals,diagnostics)`; register(name,function,factory,description,parameters). Keys/kinds/units must match factory, outputs finite JSON. Random/GA/NSGA-II support mixed types; DE/local do not. Import/register trusted extensions in your launcher before Engine/create_app. No automatic plugin download/discovery.
