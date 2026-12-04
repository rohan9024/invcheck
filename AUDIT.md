# invcheck 1.2.0 Ground-truth Audit

Audit date: 2026-12-04

## Registry state

| Claim | Result | Evidence |
|---|---|---|
| npm 1.2.0 is published | VERIFIED | `npm view invcheck version` returned `1.2.0` |
| PyPI 1.2.0 is published | VERIFIED | `pip index versions invcheck` returned `1.2.0` |
| Python baseline is green | VERIFIED | `pytest -q` returned 6 passed |
| TypeScript baseline is green | VERIFIED | `npm test` returned 5 passed |

## Implementation claims

| Area | Classification | Finding |
|---|---|---|
| Python Decimal core | PARTIAL | Core verification uses Decimal, but canonical serialization still exposes floats. |
| TypeScript BigInt core | PARTIAL | BigInt engine exists, but normalization and report paths still use JS numbers/`parseFloat`. |
| Safe repairs | VERIFIED | Python exposes suggest/apply separation; TypeScript exposes repair output but lacks guarded RFC-6902 parity. |
| Provider adapters | PARTIAL | Adapter entry points exist; coverage is not yet a shared conformance contract. |
| MarkItDown plugin | FALSE | Entry point targets `register_converters` rather than the module expected by the loader. |
| MCP | PARTIAL | Python stdio server exists; tool set, schemas, annotations, and TS parity are incomplete. |
| n8n package | PARTIAL | Package and node shell exist; real verification execution is not wired. |
| GitHub Action | PARTIAL | Basic path validation exists; required formats, annotations, profiles, and failure policy are missing. |
| CI publishing | PARTIAL | Workflows exist; release Node version and package verification need hardening. |
| Browser playground | FALSE | `/docs` does not exist. |
| Shared 200+ fixtures | FALSE | No shared fixture corpus exists. |
| Property tests | FALSE | Hypothesis/fast-check suites do not exist. |
| Benchmarks | FALSE | No reproducible benchmark runner/results exist. |

This audit deliberately distinguishes working code from planned or starter surfaces.

## Post-implementation status

The Phase 1–5 execution added the missing local release surfaces and verified them in `RELEASE_REPORT.md`. Remaining partials are intentionally documented there: official EN 16931 certification, full country registry coverage, external registry listings, and human-controlled publication.
