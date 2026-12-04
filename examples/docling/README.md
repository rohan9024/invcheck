# Docling + invcheck

```python
from invcheck import from_docling, verify
document = from_docling({"invoice_number": "D-1", "line_items": [{"quantity": "2", "unit_price": "10", "line_total": "20"}], "subtotal": "20", "tax_total": "0", "grand_total": "20"})
print(verify(document.to_dict()).summary)
```
