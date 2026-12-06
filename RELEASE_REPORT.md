# invcheck 2.1.0 release verification

Status: v2.1 implementation and local artifact verification complete; publishing, tagging, and pushing were not performed.

## Observed verification

| Check | Observed result |
|---|---|
| Python tests | `23 passed` |
| Python mypy | `Success: no issues found in 53 source files` |
| Pytest11 discovery | Installed wheel `pytest --trace-config` registered `invcheck.pytest_plugin`; both CLI options were present |
| Python wheel/sdist | `Successfully built invcheck-2.1.0.tar.gz` and `invcheck-2.1.0-py3-none-any.whl`; bundled skill resources and pytest entry point present |
| External Python wheel | Fresh venv contained only `invcheck==2.1.0` and bootstrap `pip`; `doctor`, benchmark `500/0`, convert, view, fuzz, skill installation, and import/`py.typed` checks passed |
| External Python server | `/health` and `/v1/verify` returned `200`; `X-InvCheck-Receipt` was present |
| TypeScript tests | `17 passed, 0 failed`; shared parity corpus asserted exactly `500` cases |
| External npm tarball | `invcheck-2.1.0.tgz`; all advertised ESM/CJS subpaths loaded; `doctor`, benchmark `500/0`, convert, view, and fuzz passed |
| n8n bundle/runtime | esbuild bundle passed `node --check`; `verify`, `suggest`, `apply`, `match`, and `qr` execute smoke calls passed |
| Browser playground | static build completed, including HTML export button |
| Documentation | root and Python README byte-identical; package/server/docs version `2.1.0` |
| Ruff | Installed and executed; reports 281 legacy style findings in the existing codebase, so it is not claimed green |
| Git diff | `git diff --check` passed; only line-ending normalization warnings were emitted |

The 500-case benchmark is a deterministic synthetic measurement and is not a real-world extractor accuracy claim.

## Implemented v2.1 surfaces

- Native `pytest11` plugin with assertion fixtures and an accuracy gate.
- Bundled Agent Skill plus `invcheck skill show/install` for Claude, Cursor, Codex/Agents, Copilot, or all targets.
- Deterministic UBL 2.1 and CII XML generators with validation, credit-note support, escaping, tax subtotals, and CLI conversion.
- XSS-safe standalone HTML reports with tax buckets, repair diffs, audit receipts, and hybrid mismatch tables.
- Dependency-free dataframe batch verification and lazy DuckDB UDF registration.
- Stdlib `ThreadingHTTPServer`, OpenAPI/docs endpoints, RFC 9457-style errors, receipts, FastAPI lazy gate, and non-root Dockerfile.
- DATEV EXTF export, formula-injection protection, and payout reconciliation.
- Deterministic invoice chaos/fuzz suite with CLI output.
- AP forensic heuristics for split invoices, disguised collisions, round numbers, Benford sample sizing, and dual currency.
- W3C PROV/OpenTelemetry-compatible telemetry, pre-commit hooks, and `doctor` diagnostics.

## Compliance boundary

EN 16931/XRechnung/Peppol remains deterministic local pre-flight validation. Official KoSIT/CEN Schematron certification and live registry checks remain explicit external steps.

## Remaining external steps

Human review, commit, tag, registry publication, official validator certification, and real-world corpus expansion remain outside this execution.
