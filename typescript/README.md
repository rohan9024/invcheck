# invcheck

Deterministic financial-integrity verification for AI-extracted invoices and related financial documents.

```bash
npm install invcheck
```

```ts
import { verifyInvoice, fromDocling, toLLMFeedback } from 'invcheck';

const report = verifyInvoice(fromDocling(extractedJson));
if (!report.isValid) console.error(toLLMFeedback(report));
```

The TypeScript package provides exact decimal arithmetic, extraction adapters, identifier checksums, tax checks, MCP handlers, and explicit repair helpers. Verification is read-only. Repairs should be treated as proposals and reviewed before accounting or payment use.

Default rounding is commercial `HALF_UP`; `HALF_EVEN` is explicit opt-in compatibility behavior. The package does not replace official EN 16931/Schematron validators.

## CLI

```bash
npx invcheck invoice.json
npx invcheck invoice.json --repair suggest --out repaired.json
```

## Development

```bash
npm ci
npm test
```

MIT License.
