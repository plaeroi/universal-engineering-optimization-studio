# API

`ueos serve` binds127.0.0.1:8765. `/docs` is local reference; `/openapi.json` machine contract. Body limit1MiB; unknown fields/nonfinite data/unsupported schemas fail.422=contract error;400=invalid operation/model;404=missing;403=Origin rejection;413=oversized body.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Version/schema |
| GET | `/api/evaluators`, `/api/evaluators/{name}` | Templates, versions, environmental parameters |
| GET | `/api/algorithms` | Names/capabilities |
| POST | `/api/problems/validate`, `/api/problems` | Validate/save full Problem |
| GET | `/api/problems` | Definitions |
| GET/POST | `/api/studies` | List/create(full Problem) |
| GET | `/api/studies/{id}` | Status/problem/reason/calls |
| POST | `/api/studies/{id}/{start,pause,resume,cancel}` | Controls |
| GET | `/api/studies/{id}/evaluations` | offset/limit(max10000) |
| GET | `/api/studies/{id}/evaluations/{eid}` | Candidate |
| GET | `/api/studies/{id}/{pareto,convergence,events}` | Recorded analysis |
| GET | `/api/studies/{id}/compare?a=0&b=1` | Deltas/dominance |
| GET | `/api/studies/{id}/hypervolume?reference=[4,4]` |2D volume, original-direction reference |
| POST | `/api/studies/{id}/analysis/sensitivity` | candidate_id,method central/forward/morris,step,trajectories,seed |
| POST | `/api/studies/{id}/analysis/robustness` | candidate_id,parameters,samples,seed,probability,risk |
| GET | `/api/studies/{id}/export?format=json` | Versioned provenance |
| GET | `/api/studies/{id}/export?format=csv` | Namespaced columns |

Explicit parameter example:`[{"id":"load","distribution":"uniform","low":900,"high":1100}]`. Analyses use calls separate from optimization budgets. One active study is allowed per engine; another start fails rather than spawning unbounded workers. Creating a study does not evaluate it.
