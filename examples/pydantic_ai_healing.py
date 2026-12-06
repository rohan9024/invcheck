from invcheck import verify_with_healing

attempts = iter([{"invoice_number": "HEAL-1", "invoice_date": "2026-01-01", "line_items": [{"description": "Cloud Hosting", "quantity": 4, "unit_price": "19.99", "line_total": "79.69"}], "subtotal": "79.69", "tax_total": "0", "grand_total": "79.69"}, {"invoice_number": "HEAL-1", "invoice_date": "2026-01-01", "line_items": [{"description": "Cloud Hosting", "quantity": 4, "unit_price": "19.99", "line_total": "79.96"}], "subtotal": "79.96", "tax_total": "0", "grand_total": "79.96"}])
result = verify_with_healing(lambda feedback: next(attempts), max_attempts=2)
print(result.to_llm_feedback())
