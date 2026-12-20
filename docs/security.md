# Security implementation

See SECURITY.md. Origin/Host checks and byte-measured request buffering precede handling. CSP blocks external scripts/framing; local documentation and built UI need no CDN. Vite is local only.

SQL is parameterized. HTTP has no expression/file-read/code-upload/export-path endpoints. JSON is finite; CSV is namespaced with guarded formula prefixes. CLI paths are explicit and never shell-interpolated by UEOS.

The database lease prevents competing recovery owners. Evaluator exceptions are recorded, but trusted Python code is not sandboxed and timeouts cannot kill it. No authentication against local OS processes, remote production isolation, tamper-resistant audit or supply-chain signatures is claimed.
