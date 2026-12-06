from invcheck import match_documents

invoice = {"supplier_name": "Acme", "currency": "EUR", "line_items": [{"description": "Widget", "quantity": 2, "unit_price": "10.00", "line_total": "20.00"}]}
po = {"supplier_name": "Acme", "currency": "EUR", "line_items": [{"description": "Widget", "quantity": 2, "unit_price": "10.00", "line_total": "20.00"}]}
print(match_documents(invoice, po))
