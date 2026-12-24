# invcheck 3.0 execution progress

## v3.0 trust-engine extension

Core v3.0 implementation is in progress. The v2.1 baseline remains green while the four mandatory compatibility fixes and stdlib-only trust-engine modules are added behind backward-compatible APIs.

## Phase 0 — repository audit

Complete. The initial baseline was Python `12 passed` and TypeScript `10 passed`; the repository already contained arithmetic, XML guards, adapters, MCP, action, n8n, playground, and a 200-case corpus.

## Phase 1 — PIP-first core and parity

Complete for the local scope. Python packaging is dependency-free at runtime with optional extras and plugin entry points. TypeScript publishes dual ESM/CJS root and subpath exports. Both runtimes expose strict/normalize/repair reporting, evidence grounding, audit receipts, ingestion, adapters, offline IDs/tax helpers, pure-code EN 16931 pre-flight, MCP, CLI, and matching surfaces.

## Phase 2 — distribution and verification

Complete locally. The corpus now contains 500 deterministic fixtures. Python and TypeScript tests, clean Python install, mypy, n8n bundle, browser static build, CLI bench, root/subpath ESM/CJS smoke tests, and git hygiene checks were executed. See `RELEASE_REPORT.md` for exact observed outputs.

## External boundary

No registry publication, git push, official KoSIT/CEN validator invocation, or real-world accuracy claim was made. Those require human release approval or external systems.

## Phase 3 — v2.1 growth surfaces

Complete for the local pure-code scope. The pytest11 plugin, Agent Skill, XML generators, HTML renderer, data/server/accounting/fuzz/forensics/telemetry bridges, version synchronization, and isolated wheel/npm verification are documented in `RELEASE_REPORT.md`.
