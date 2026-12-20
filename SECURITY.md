# Security

UEOS is a single-user localhost application. `ueos serve` binds127.0.0.1. Host/browser Origin checks reject unrelated hosts/origins. Bodies are capped at1MiB including streamed transfers. SQL uses bound parameters; CSV formula prefixes are guarded; evaluator output must be finite JSON. API documentation works without a CDN.

There is no expression interpreter, pickle loader, shell-execution endpoint, code/solver upload or plugin download endpoint. Registered Python evaluators are trusted and run with UEOS privileges; inspect their code. CORS allows local UI origins and the configured server port.

The API is not authenticated against local processes/other OS users. Do not expose it publicly or use it as a multi-tenant service. Protect databases/exports using OS permissions. Do not share a live SQLite file across machines; use `--db` on a local nonsynced disk for sustained work.

Report suspected vulnerabilities privately to the maintainer through an available private channel; no fabricated reporting address is supplied. Include affected versions and a minimal nonsensitive reproduction. Tests and dependency scans are evidence, not a comprehensive external audit.

## Private disclosure on GitHub

Use **Security → Report a vulnerability** when available. If the option is unavailable, request a private contact without describing the issue publicly. Include affected versions, impact and a small synthetic reproduction. Remove credentials, local account names and proprietary model data.
