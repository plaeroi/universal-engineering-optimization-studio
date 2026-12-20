# CLI

`ueos --version`; `doctor`; `evaluators list`; `algorithms list`; `example NAME --output problem.json`; `problems validate problem.json`.

`studies create FILE`, `run ID`, `status ID`, `resume ID`, `cancel ID`, `results ID`, `export ID --format json|csv [--output FILE]`, `list`. Global `--db PATH` precedes command. `serve --port 8765` runs local API/UI and adds its port to trusted local origins.

Exit0=command completed;2=invalid input/missing resource/OS error. JSON output except raw CSV/server logs. Inspect returned state/reason for numerical FAILED results; transport success is distinct from study success.

run/resume block while owning database. Separate CLI cannot control that active database; use UI/API or SDK in the same process. Durably PAUSED studies can resume through CLI after the previous owner closes.
