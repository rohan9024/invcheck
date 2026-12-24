# invcheck 3.0.0 for TypeScript — The Financial Trust Engine for AI

Zero-runtime-dependency deterministic financial integrity and e-invoice pre-flight verification.

```bash
npm install invcheck
```

```ts
import { verifyInvoice, checkFile, validateEInvoice } from 'invcheck';

const report = verifyInvoice(invoiceJson, { mode: 'strict' });
if (!report.isValid) console.error(report.findings);
```

The core uses exact scaled-integer decimal math. `strict` is read-only; `normalize` canonicalizes; `repair` emits guarded RFC 6902 proposals and re-verifies. XML parsing rejects DTD/entity declarations and excessive nesting. EN 16931/XRechnung/Peppol support is pure-code deterministic pre-flight validation, not an implicit KoSIT/CEN Schematron certification.

Subpaths support `ids`, `tax`, `en16931`, `adapters`, `zod`, `ai`, `match`, `cli`, and `mcp`. The package publishes both ESM and CommonJS entry points plus type declarations.

v2.1 adds deterministic `toUblXml`/`toCiiXml` conversion, XSS-safe `renderHtml`, DATEV `toDatevExtf`, payout reconciliation, deterministic fuzz suites, AP forensic signals, W3C PROV/OpenTelemetry-compatible telemetry, `doctor`, `skill`, `convert`, `view`, and `fuzz` CLI commands. These remain zero-runtime-dependency APIs.

```bash
npx invcheck verify invoice.json --format json
npx invcheck bench
```

MIT License.
