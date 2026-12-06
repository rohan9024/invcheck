from invcheck.accounting import to_datev_extf

print(to_datev_extf([{"invoice_number": "EX-1", "invoice_date": "2026-01-31", "currency": "EUR", "supplier_name": "Acme", "subtotal": "100.00", "tax_total": "19.00", "grand_total": "119.00"}]))
