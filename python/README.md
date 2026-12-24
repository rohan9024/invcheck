<!-- mcp-name: io.github.rohan9024/invcheck -->
# invcheck 3.0.0 — The Financial Trust Engine for AI

> AI extracts. `invcheck` verifies. Humans approve. Systems execute.

## The pytest & deterministic financial-integrity gate for AI-extracted invoices

`invcheck` validates invoice arithmetic, extractor evidence, payment identifiers, and pure-Python EN 16931 pre-flight rules before data reaches an ERP or payment workflow.

It is designed for Docling, MarkItDown, AWS Textract, Azure, Google Document AI, Reducto, Veryfi, Mistral OCR, VLMs, and structured LLM extraction.

### Why invcheck

- Zero third-party runtime dependencies in the Python and TypeScript cores.
- Exact `Decimal`/scaled-integer arithmetic with locale-aware number parsing.
- Safe UBL 2.1 / UN/CEFACT CII XML parsing and embedded Factur-X/ZUGFeRD PDF XML extraction.
- Explicit `strict` (read-only), `normalize`, and `repair` modes.
- Guarded RFC 6902-style patches, stale-input rejection, re-verification, triage, and SHA-256 audit receipts.
- Offline identifiers, VAT/GST rates, QR cross-checks, invoice/PO/GRN matching, and evidence-grounding checks.
- Honest compliance boundary: local deterministic pre-flight validation; official KoSIT/CEN Schematron remains an explicit external bridge.
- Native pytest gates, Agent Skills installation, zero-dependency HTTP serving, DATEV export, payout reconciliation, fuzzing, AP forensic signals, W3C PROV, and OpenTelemetry-compatible attributes.

## Install

```bash
pip install invcheck
pip install 'invcheck[pydantic]'
pip install 'invcheck[ai]'
pip install 'invcheck[docling]'
pip install 'invcheck[markitdown]'
pip install 'invcheck[data]'
pip install 'invcheck[fastapi]'
```

The TypeScript package is also zero-runtime-dependency:

```bash
npm install invcheck
```

## 30-second Python quickstart

```python
from invcheck import check_file

report = check_file("invoice.json", pack="en16931", mode="strict")
print(report.status, report.triage)
print(report.to_llm_feedback())
```

`check_file()` accepts JSON, UBL/CII XML, CSV, XLSX, bytes, streams, and PDF/A-3 files containing embedded Factur-X/ZUGFeRD XML. Visual-only PDFs require an explicit extractor callback.

## Convert, view, serve, and install the Agent Skill

```bash
invcheck convert invoice.json --to ubl --profile peppol -o invoice.xml
invcheck convert invoice.json --to cii --profile factur-x -o invoice.xml
invcheck view invoice.json -o report.html
invcheck skill install --target all --dir .
invcheck doctor
invcheck serve --host 127.0.0.1 --port 8000
```

`invcheck serve` uses only the Python standard library and exposes `/health`, `/openapi.json`, `/docs`, `/v1/verify`, `/v1/repair`, `/v1/check-file`, `/v1/convert`, `/v1/match`, and `/v1/ids/check`. Every response carries an `X-InvCheck-Receipt` digest and malformed or oversized requests use RFC 9457-style problem details.

## XML, HTML, data, and accounting bridges

```python
from invcheck import to_ubl_xml, to_cii_xml, render_html, to_datev_extf
from invcheck.df import verify_dataframe
from invcheck.forensics import analyze_invoice_batch

ubl = to_ubl_xml(invoice_json, profile="peppol")
cii = to_cii_xml(invoice_json, profile="factur-x")
page = render_html(report)
batch = verify_dataframe([invoice_json])
datev = to_datev_extf([invoice_json])
signals = analyze_invoice_batch([invoice_json])
```

The XML generators run deterministic pre-flight checks by default and escape all user content. The HTML renderer has no external assets and escapes invoice data. DATEV output neutralizes spreadsheet formula prefixes. Dataframe engines, FastAPI, DuckDB, Polars, Pandas, and OpenTelemetry remain optional lazy imports.

## Pytest gates, fuzzing, and forensic review

```bash
pytest --invcheck-pack eu-peppol --invcheck-min-accuracy 1.0
invcheck fuzz invoice.json --count 25 --seed 42 --out-dir fuzz_out
```

The pytest11 plugin provides `invcheck_assert_valid`, `invcheck_assert_match`, and `invcheck_eval_gate`. Fuzz cases are deterministic and labeled with the expected fault. `analyze_invoice_batch` reports review-only split-invoice, disguised-number collision, round-number, Benford sample-size, and dual-currency signals; it never auto-rejects or changes a payment.

## Extraction adapters

```python
from invcheck import from_docling, from_markitdown, from_textract, verify

invoice = from_docling(docling_json)
print(verify(invoice).to_dict())
invoice = from_markitdown(markdown_or_json)
invoice = from_textract(analyze_expense_json)
```

All provider SDKs are optional; adapters consume exported JSON and preserve only provenance supplied by the extractor.

## Self-healing extraction retry

```python
from invcheck import verify_with_healing

result = verify_with_healing(lambda feedback: extract_invoice(feedback), max_attempts=2)
if not result.is_valid:
    print(result.to_llm_feedback())
```

Lazy integration helpers are available under `invcheck.integrations.pydantic`, `pydantic_ai`, `instructor`, `langchain`, `llamaindex`, and `crewai`.

## Hybrid PDF fraud cross-audit

```python
from invcheck import verify_hybrid_pdf

audit = verify_hybrid_pdf("invoice.pdf", visual_invoice=ocr_invoice_json)
if not audit["is_valid"]:
    print(audit["issues"])
```

The audit compares the human-visible extraction with the legally relevant embedded XML for invoice number, IBAN, totals, tax, and line amounts.

## EN 16931 and e-invoice pre-flight

```python
from invcheck import parse_einvoice, validate_einvoice, to_ubl_payload

invoice = parse_einvoice(ubl_or_cii_xml)
result = validate_einvoice(invoice, pack="eu-de")
payload = to_ubl_payload(invoice)
```

Supported local profiles include `en16931`, `eu-de`/XRechnung, `eu-fr`, `eu-peppol`, and `in-gst`. This is deterministic pre-flight validation, not a claim of official Schematron certification.

## Matching, identifiers, and QR checks

```python
from invcheck import match_documents, check_tax_id, verify_qr_payload

decision = match_documents(invoice_json, purchase_order_json, goods_receipt_json)
iban = check_tax_id("DE89370400440532013000", "iban")
qr = verify_qr_payload(epc_or_swiss_payload, invoice_json)
```

The offline layer covers IBAN/BIC, EU VAT formats/checks, GSTIN/PAN/ABN/EIN, SIREN/SIRET, CNPJ, Japan T-numbers, tax-rate tables, and EPC/Swiss/GST/ZATCA payload shapes. Registry status remains `unknown` unless a caller explicitly supplies a live client.

## CLI, CI, MCP, n8n, and browser playground

```bash
invcheck verify invoice.json --pack en16931 --format json
invcheck scan invoices/ --format sarif
invcheck scan invoices/ --format junit
invcheck scan invoices/ --format csv
invcheck match invoice.json po.json grn.json
invcheck bench
invcheck mcp --help
invcheck doctor
```

Use the repository `action.yml` for GitHub Actions, `server.json` for MCP registry metadata, `n8n-nodes-invcheck` for n8n, and `playground/index.html` for a static zero-upload browser surface.

Example MCP desktop configuration:

```json
{
  "mcpServers": {
    "invcheck": { "command": "invcheck-mcp" }
  }
}
```

## TypeScript subpaths

```ts
import { verifyInvoice, checkFile, validateEInvoice } from "invcheck";
import { checkTaxId } from "invcheck/ids";
import { withInvCheckRetry } from "invcheck/ai";

const report = verifyInvoice(invoiceJson, { mode: "strict" });
```

Published subpaths include `ids`, `tax`, `en16931`, `adapters`, `zod`, `ai`, `match`, `cli`, `mcp`, `accounting`, `forensics`, `telemetry`, and `html`, with ESM, CommonJS, and declaration exports. TypeScript also supports `npx invcheck convert`, `view`, `skill`, `fuzz`, `doctor`, and `bench`.

## 30-second trust-engine quickstart

```bash
pip install invcheck
invcheck verify invoice.json
invcheck score invoice.json --format markdown
```

```python
from invcheck import InvoiceVerifier, verify

invoice = {"subtotal": 300, "tax": 57, "total": 357}
report = verify(invoice)
assert report.verdict == "PASS"
decision = InvoiceVerifier(secret_key="local-demo-secret").authorize(invoice)
```

The core has no runtime dependencies. Use `uvx invcheck`, Poetry, or `pip` as preferred by your environment. Optional provider integrations remain lazy extras.

| Question | invcheck v3.0 answer |
|---|---|
| Does arithmetic reconcile? | Exact Decimal/PreciseDecimal equations with source fields |
| Is evidence grounded? | Evidence graph separates math validity from source support |
| Can an agent pay? | Only after a fail-closed HMAC authorization gate |
| Does data leave the machine? | No network call in default core verification |

> **Break invcheck:** change one digit in `subtotal`, `tax`, `total`, or an IBAN and inspect the explicit `FAIL`, `INDETERMINATE`, risk verdict, equation, and money-at-risk output.

## Safety and release boundary

XML DTD/entity declarations, oversized payloads, and excessive nesting are rejected. Prompt-injection-like payment instructions and OCR digit-fudging are flagged. No external validator, network registry, JVM, or payment mutation runs by default.

MIT License.
