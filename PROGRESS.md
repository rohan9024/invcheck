# Execution Progress

## Phase 0 — Ground-truth audit
Status: COMPLETE

Commands run:

- `npm view invcheck version dist-tags --json` → npm latest `1.2.0`
- `pip index versions invcheck` → PyPI latest `1.2.0`
- `PYTHONPATH=src pytest -q` → 6 passed
- `npm test` → 5 passed

Baseline observations before implementation:

- MarkItDown entry point targeted a function instead of the plugin module.
- TypeScript monetary normalization used `parseFloat` and numeric fields.
- CLI/MCP/profiles were not fully symmetrical.
- XML security, QR verification, matching, shared conformance, property tests, benchmarks, the browser playground, and the complete n8n runtime were baseline gaps addressed in the phases below.
- No publish or push is authorized for this directive.

## Phase 1 — Hardening and parity
Status: COMPLETE

Commands run:

- Python baseline + security/property tests → 12 passed
- TypeScript build + conformance/property/security tests → 10 passed
- Fresh Python wheel install → CLI, MCP, and MarkItDown entry point verified
- TypeScript ESM package install → exports and CLI verified
- n8n esbuild bundle → succeeded; runtime dependencies `{}`

## Phase 2 — Financial and anti-fraud features
Status: COMPLETE for implemented local scope

Implemented: currency precision, withholding fields, tax-inclusive solver, QR cross-check, stateless matching, structured offline identifier status, guarded patches, XML security limits, and expanded MCP tools.

## Phase 3 — Conformance and benchmarks
Status: COMPLETE for current corpus

Implemented: 200 shared synthetic fixtures, Python/TypeScript parity tests, immutability/determinism property-style tests, and Python/Node benchmark runners.

## Phase 4 — Integrations and playground
Status: COMPLETE for local release surfaces

Implemented: bundled browser playground, n8n bundle, MCP registry file, GitHub Action inputs, offline examples, and release workflows.

## Phase 5 — Release report and artifact verification
Status: COMPLETE — PRE-PUBLISH

Commands run:

- `python -m build --outdir dist-release-1.3` → wheel and sdist built
- `python -m twine check dist-release-1.3/*` → both passed
- Fresh wheel install → CLI, MCP, and MarkItDown entry point verified
- `npm run build` and `npm pack` → passed
- Clean npm tarball install → ESM exports and CLI verified
- `RELEASE_REPORT.md` written with measured results and explicit partials

Open items:

- Human review, commit, tag, push, and registry publication remain intentionally outside this execution.

## Pre-release blocker pass
Status: COMPLETE

Implemented and verified:

- npm repository, homepage, bugs, exports, and dual ESM/CJS package entry points.
- Dedicated `invcheck-mcp` packaged launcher with automatic stdio mode.
- Guarded TypeScript CLI repair flow with suggest/apply and re-verification.
- Python and TypeScript profile, compliance, rounding, format, tolerance, and failure-policy wiring.
- Release workflow test gates and PyPI dry-run protection.
- Removal and ignore rule for `python/dist-release-1.3/`.
- Final `pytest`, `npm ci && npm test`, `npm pack`, external tarball ESM/CJS imports, MCP initialization, and git-status checks.
