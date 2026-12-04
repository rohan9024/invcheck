# invcheck 1.3.0 Pre-publish Release Report

Release status: READY FOR HUMAN REVIEW; not published or pushed by this execution.

## Registry baseline

| Claim | Command | Result |
|---|---|---|
| npm baseline | `npm view invcheck version` | `1.2.0` before this iteration |
| PyPI baseline | `pip index versions invcheck` | `1.2.0` before this iteration |
| release version | source/package metadata | `1.3.0` |

## Tests and conformance

| Check | Command | Result |
|---|---|---|
| Python tests | `PYTHONPATH=src pytest -q` | 12 passed |
| TypeScript tests/build | `npm test` | 10 passed |
| Shared fixtures | Python and Node conformance tests | 200/200 passed in both runtimes |
| Property-style tests | Python and TypeScript deterministic generators | Immutability and determinism assertions passed |
| XML security | DTD/entity/depth tests | Passed in both runtimes |
| Browser bundle | `node --input-type=module` import | `verifyInvoice` and `suggestPatches` exported |
| n8n bundle | esbuild bundle | Succeeded; package runtime dependencies `{}` |

## Benchmarks executed on this machine

Python result:

- Runtime: Python 3.10.11
- Platform: Windows-10-10.0.26300-SP0
- Fixtures: 200
- Median: 0.215950 ms
- p95: 0.379800 ms
- Throughput: 3619.30 docs/sec

TypeScript result:

- Runtime: Node v22.22.2
- Fixtures: 200
- Median: 0.105300 ms
- p95: 0.349500 ms
- Throughput: 6562.43 docs/sec

These are local measurements for the checked corpus, not universal performance claims.

## Implemented in 1.3.0

- Correct module-based MarkItDown plugin entry point with interface version marker.
- Arbitrary-scale TypeScript BigInt decimal engine.
- String-based TypeScript monetary normalization without `parseFloat`.
- Currency minor-unit helpers for zero-, two-, and three-decimal currencies.
- Tax-inclusive reverse calculation helper.
- Withholding and retention fields in due reconciliation.
- Locale-aware decimal parsing improvements.
- Secure Python and TypeScript XML pre-flight readers.
- DTD/entity rejection, 5 MB size limit, and 64-level nesting limit.
- Guarded RFC 6902-style patches with `test` operations.
- Stale-patch rejection and apply-time re-verification in Python.
- 200 shared conformance fixtures.
- Deterministic immutability and perturbation tests.
- QR payload cross-check helpers for EPC/Swiss formats.
- Stateless two-way/three-way matching helpers.
- Structured offline-first tax-ID results.
- Expanded MCP tools and annotations.
- MCP stdio payload-size protection.
- Profile parity including goods receipts.
- Python and TypeScript CLI surface expansion.
- Node `invcheck-mcp` bin alias.
- Node 22 release workflow and npm provenance setup.
- PyPI Trusted Publishing workflow setup.
- GitHub Action input surface.
- Bundled n8n package with real TS-core verification operations.
- 100% client-side browser playground.
- Security, contributing, releasing, skill, changelog, and EN 16931 coverage docs.

## EN 16931 scope

The implementation is a local arithmetic pre-flight and does not claim certification.

- Listed local pre-flight families implemented: 5 of 9.
- Covered: line, subtotal, tax, total arithmetic, and VAT breakdown consistency.
- Not implemented: the remaining listed BR-CO families and BR-DE country rules.
- Official KoSIT/Schematron validation remains external.

## Explicit partials

- Country registry coverage is intentionally conservative; unsupported algorithms return `UNSUPPORTED` or `checksum_ok: null` rather than invented validation.
- The MarkItDown plugin provides the correct discovery hook and verification adapter; it is not a full custom converter for every MarkItDown file type.
- The n8n package is bundled and operational for the implemented operations, but its final community-node review/listing is external.
- QR parsing covers the implemented common payload shapes; it is not a legal payment-system certification.
- The 200 cases are deterministic synthetic conformance fixtures, not a claim about real-world extractor accuracy.
- Browser playground is static and zero-upload; GitHub Pages deployment is external.

## Artifact checks

- Python wheel and sdist built successfully.
- `twine check` passed for both Python artifacts.
- Fresh Python wheel install verified `invcheck --help`, `invcheck-mcp`, and MarkItDown entry-point metadata.
- TypeScript package built and packed successfully with `LICENSE` and README included.
- Clean tarball install verified ESM exports and `npx invcheck --help`.

## Publishing boundary

Per the execution directive, this run did not execute `git push`, `npm publish`, or `twine upload`.

## Final pre-release blocker pass

- `typescript/package.json` now contains the requested repository, homepage, bugs, and conditional exports metadata.
- The npm-only `n8n-community-node-package` keyword was removed; it remains scoped to the n8n package.
- `npm ci` succeeds with the synchronized lockfile and `fast-check` dev dependency.
- `npm run build` creates `dist/index.js`, `dist/index.mjs`, `dist/index.d.ts`, and the dedicated `dist/invcheck-mcp.js` launcher.
- Guarded TypeScript CLI repair uses `suggestPatches()` / `applyPatches()` and includes preflight/reverification output.
- Python and TypeScript CLI profile, compliance, rounding, output-format, tolerance, repair, and failure-policy flags are wired.
- Release workflow runs Python tests before build, TypeScript tests before publish, and skips PyPI publication for manual dry-runs.
- `python/dist-release-1.3/` was removed and added to `.gitignore`.
- `python/README.md` contains the exact MCP Registry marker.

Final command results:

- Python: `12 passed in 1.81s`
- TypeScript: `10 passed, 0 failed`
- External packed ESM import: `esm function function function`
- External packed CJS import: `cjs function function function`
- External packed `npx invcheck-mcp`: MCP initialize returned server version `1.3.0`
