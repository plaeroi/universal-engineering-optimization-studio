# Contributing

Create a virtual environment and install `.[dev]`; use Node24 and `npm ci` in frontend. Follow README test/build commands. Python uses Ruff; TypeScript/CSS uses Prettier. Keep numerical code independent of UI/network services.

Mathematical changes need independent reference calculations, declared domains/tolerances and regression tests. Never compute expected output using the production implementation. Report stochastic quality with seeds/budgets/reference sets; no unsupported global-optimality claim. Test mixed variables, failure semantics and budget enforcement where affected.

Describe behavior changes and executed validation in PRs, including platform gaps. Preserve schemas or add explicit versioned migrations. Do not commit environments, databases, private exports, built assets or secrets. Dependency updates must preserve compatibility and rerun scientific/browser checks.
