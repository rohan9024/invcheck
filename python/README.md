<!-- mcp-name: io.github.rohan9024/invcheck -->
# invcheck for Python

Deterministic financial integrity checks for invoices, receipts, purchase orders, credit notes, and expense reports.

```bash
pip install invcheck
```

```python
from invcheck import verify, from_docling, suggest_patches

invoice = from_docling(extracted_json)
result = verify(invoice.to_dict())
if not result.is_valid:
    print(result.to_llm_feedback())
patches = suggest_patches(invoice.to_dict())
```

The core has no runtime dependencies. Provider SDKs are optional and lazy. `verify()` is read-only. Repairs emit guarded RFC 6902-style patches and require explicit application.

Default monetary rounding is commercial `HALF_UP`; `HALF_EVEN` is opt-in. The local arithmetic layer is a pre-flight check and does not replace official EN 16931/Schematron validators.

## Integrations

```python
from invcheck import from_markitdown, from_textract, from_azure, from_google_docai
from invcheck import match_documents, verify_qr_payload, check_tax_id
```

MCP:

```bash
invcheck-mcp
```

Development:

```bash
python -m pip install -e '.[dev]'
pytest -q
```

MIT License.
