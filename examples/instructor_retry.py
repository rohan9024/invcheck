from invcheck import validate_extraction

payload = {"invoice_number": "INS-1", "invoice_date": "2026-01-01", "line_items": [{"quantity": 2, "unit_price": "5.00", "line_total": "10.00"}], "subtotal": "10.00", "tax_total": "0", "grand_total": "10.00"}
result, feedback = validate_extraction(payload)
print(result.is_valid, feedback)
