# invcheck

Deterministic financial-integrity verification for AI-extracted invoices, receipts, purchase orders, credit notes, and expense reports.

`invcheck` sits between an extractor and an ERP/ledger:

```text
Docling / MarkItDown / OCR / VLM / UBL-CII XML
                    ↓
        canonical normalization + exact Decimal math
                    ↓
      verify → suggest JSON Patch → explicit apply
                    ↓
                  ERP / ledger
```

## Install

```bash
pip install invcheck
npm install invcheck
```

## Python

```python
from invcheck import verify, suggest_patches, from_docling

invoice = from_docling(extracted_json)
result = verify(invoice.to_dict())
print(result.to_llm_feedback())
patches = suggest_patches(invoice.to_dict())
```

The core has no runtime dependencies. Provider SDKs are optional: adapters consume exported JSON structures. Repairs are policy-gated and emit JSON-pointer patches with `EXACT` or `DERIVED` classifications.

## TypeScript

```ts
import { verifyInvoice, fromDocling, toLLMFeedback } from 'invcheck';

const report = verifyInvoice(fromDocling(extractedJson));
if (!report.isValid) console.error(toLLMFeedback(report));
```

Default rounding is commercial `HALF_UP`. `HALF_EVEN` is available only as an explicit compatibility option. The library does not claim to replace official EN 16931/Schematron validators; it provides the local arithmetic and ingestion gate plus integration hooks.

## Automation surfaces

- `invcheck-mcp` / MCP tooling
- GitHub Action via `action.yml`
- MarkItDown plugin entry point
- `n8n-nodes-invcheck` starter package
- CI publishing with PyPI Trusted Publishing and npm provenance

## Safety

`verify()` is read-only. `suggest_patches()` produces a dry-run. Applying repairs is explicit. Never use automated repair as a substitute for accounting controls or official jurisdiction validators.

## License

MIT
