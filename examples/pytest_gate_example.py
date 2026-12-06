"""Run with: pytest --invcheck-pack eu-peppol --invcheck-min-accuracy 1.0."""

from invcheck import verify


def test_invoice_gate(invcheck_assert_valid, invcheck_eval_gate):
    invoice = {"invoice_number": "EX-1", "invoice_date": "2026-01-01", "currency": "EUR", "line_items": [{"quantity": 1, "unit_price": "10.00", "line_total": "10.00"}], "subtotal": "10.00", "tax_total": "0.00", "grand_total": "10.00"}
    invcheck_assert_valid(invoice)
    invcheck_eval_gate(invoice, True)
