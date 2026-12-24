# invcheck v3.0.0 release verification

## Release state

The v3.0.0 source tree is pushed to GitHub. `main` is at `bf516aa` with the
credential-hardened publishing workflow, while the currently published
annotated `v3.0.0` tag still resolves to the earlier release commit `1d997ca`.
The first tag-triggered publish run reached both package jobs but failed at
external credential configuration:
PyPI reported `invalid-publisher` because the workflow lacked its `pypi`
environment, and npm returned `404` because no usable `NPM_TOKEN` secret or npm
Trusted Publisher was configured.

## Observed verification

| Gate | Exact observed result |
|---|---|
| Python regression suite | `35 passed` |
| TypeScript build and test suite | `npm test`: `23 passed`; `npm run build`: exit `0` |
| Python static typing | `mypy src/invcheck`: `Success: no issues found in 62 source files` |
| Zero-network core | `test_v30_default_verify_and_cli_make_no_network_calls`: passed; `35 passed` total |
| Shared parity corpus | TypeScript: `500 cases`, all matching |
| Python built-in InvoiceBench | `500 cases`, `correct=500`, `accuracy=1.0`, zero false positives/negatives |
| Fresh wheel build | `Successfully built invcheck-3.0.0.tar.gz and invcheck-3.0.0-py3-none-any.whl` |
| Fresh npm tarball | `invcheck-3.0.0.tgz`, package size `79.0 kB`, shasum `ff8a3525bfc6449618721d2a393e55fa869d8d91`, `0` runtime dependencies |
| Fresh wheel install | `pip list`: only `invcheck 3.0.0`, `pip`, and `setuptools` |
| Installed CLI | `doctor` reported `version: 3.0.0`, zero-dependency core, bundled skill, and bundled benchmark |
| Installed CLI score | `cases=1`, `average_invcheck_score=100.0`, `PASS=1` |
| Installed CLI audit | `audit verify`: `status=VALID`, `valid=true` |
| Installed HTTP API | `/health` returned `200`, `version=3.0.0`; oversized request returned `413`; server shut down cleanly |
| Fresh npm install | ESM smoke `PASS`; CJS smoke `PASS`; installed CLI verification exited `0` |
| Playground | `node build.mjs`: `invcheck playground static build complete` |
| README parity | Root/Python SHA-256: `0EF9C860AAA05FDEB8D15F2CB073623932E5669C3C7DEE397DE9CCF83A309181` for both |
| Metadata | `server.json` parses successfully; package/skill versions are `3.0.0` |
| Diff hygiene | `git diff --check` exited `0` (Git emitted only normal CRLF conversion warnings) |
| GitHub push | `origin/main=bf516aa`; `v3.0.0^{}` resolves to `1d997ca` |
| Tag publish workflow | Run `51567570639`: tests/build passed; PyPI and npm publication failed on external publisher configuration |

## Implemented trust-engine surfaces

- Four v2.1 regressions fixed in Python and TypeScript: aliases, wrapper
  unwrapping/provenance, opt-in compliance, and honest three-way verdict parity.
- Evidence graph and extractor reconciliation, local SQLite supplier memory,
  version-pinned compliance packs, SEPA `pain.001` checks, policy-as-code,
  HMAC-bound payment authorization, offline evaluation/learning helpers,
  deterministic mock/fuzz helpers, privacy-aware HTML, badges, and portable
  audit bundles.
- Python exposes the hero `InvoiceVerifier`, `heal`, and `guard` APIs; repair
  proposals carry original/proposed values, preconditions, rollback patches,
  affected fields, and post-repair verification status.
- Python CLI now includes `score`, `mock`, `eval`, `learn`, `policy`, `audit`,
  `badge`, and `diff`; the GitHub Action emits Markdown summary, SARIF, JUnit,
  and a score output.
- Supplier memory now records identity/payment-term baselines and fail-closed
  anomaly decisions; YAML policy lists, inheritance, evaluation comparison,
  and the full nine-file audit bundle are regression-tested.
- The static playground includes the local corruption challenge, live
  PASS/FAIL/INDETERMINATE verdicts, privacy redaction, badge preview, report
  export, and Python/TypeScript snippets.

## Known release note

The repository-wide Ruff command still reports the pre-existing legacy style
backlog (`307` findings across old modules/tests). New trust-engine modules pass
`mypy`, and all functional/security regression suites pass. Ruff findings were
not auto-reformatted because that would create a broad unrelated rewrite.

## Owner deploy commands

From a clean, committed `v3.0.0` tree:

```bash
git push origin main
git tag -a v3.0.0 -m "Release invcheck 3.0.0"
git push origin v3.0.0
```

The tag starts `.github/workflows/release.yml`. PyPI uses the `pypi` GitHub
environment and npm requires the repository `NPM_TOKEN` secret; configure those
external publisher settings before rerunning the tag workflow. For a manual
local release, run `bash scripts/publish_release.sh 3.0.0`, then follow its
printed `twine upload` and `npm publish --provenance --access public` commands.
