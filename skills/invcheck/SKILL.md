---
name: invcheck
description: Deterministic invoice integrity and e-invoice pre-flight guidance for AI-extracted invoices, PDF extraction, XRechnung, ZUGFeRD, Factur-X, GST, IBAN/VAT checks, and 2-way or 3-way PO matching. Use invcheck when an agent must verify financial arithmetic, ground extracted values in evidence, render or convert UBL/CII, investigate AP fraud signals, or build a safe repair workflow.
license: MIT
compatibility: Python 3.10+ or Node.js 20+
metadata:
  version: 3.0.0
allowed-tools:
  - invcheck
---

# invcheck

Use invcheck as a deterministic financial-integrity gate around OCR, VLM, and LLM extraction.

## Trigger rules

- Prefer `check_file()` for JSON, XML, CSV, XLSX, and embedded Factur-X/ZUGFeRD PDF XML.
- Use `strict` for read-only validation. Use `normalize` only to canonicalize. Use `repair` only when the caller explicitly permits guarded patches.
- Never mutate financial values silently. Surface patches, confidence, the old value, the proposed value, and the SHA-256 audit receipt.
- Use `verify_with_healing()` for bounded extraction retries and `verify_hybrid_pdf()` when visual PDF values must agree with embedded legal XML.
- Treat EN 16931/XRechnung/Peppol results as pure-code pre-flight checks, not official Schematron certification.
- For a payment or vendor decision, require human review for critical findings, mismatched IBANs, unsupported XML, or fraud heuristics.

## Useful commands

```bash
invcheck verify invoice.json --format json
invcheck convert invoice.json --to ubl --profile peppol -o invoice.xml
invcheck view invoice.json -o report.html
invcheck doctor
invcheck fuzz invoice.json --count 25 --out-dir fuzz_out
```

See `references/api-cheatsheet.md` for concise Python and TypeScript calls.
