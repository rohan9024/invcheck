"""Verify a Docling-exported invoice without importing Docling."""
from invcheck import from_docling, verify

payload = {"invoice": {"invoice_number": "DOC-1", "invoice_date": "2026-01-01", "line_items": [{"description": "Service", "quantity": 1, "unit_price": "100.00", "line_total": "100.00"}], "subtotal": "100.00", "tax_total": "19.00", "grand_total": "119.00"}}
print(verify(from_docling(payload)).to_dict())
