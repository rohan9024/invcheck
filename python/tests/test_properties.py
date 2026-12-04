import copy
from decimal import Decimal
import invcheck
from hypothesis import given, strategies as st

def _invoice(qty, price):
    total = Decimal(qty) * Decimal(price)
    return {"invoice_number": "PROP", "invoice_date": "2026-01-01", "line_items": [{"quantity": str(qty), "unit_price": str(price), "line_total": str(total)}], "subtotal": str(total), "tax_total": "0", "grand_total": str(total)}

def test_generated_valid_invoices_pass_and_inputs_are_immutable():
    for qty in range(1, 21):
        for cents in range(1, 100, 11):
            payload = _invoice(qty, f"{cents // 100}.{cents % 100:02d}"); original = copy.deepcopy(payload)
            assert invcheck.verify(payload).is_valid
            assert payload == original

def test_monetary_perturbations_fail_deterministically():
    for cents in range(1, 100, 13):
        payload = _invoice(3, f"{cents // 100}.{cents % 100:02d}"); payload["grand_total"] = str(Decimal(payload["grand_total"]) + Decimal("0.10"))
        first = invcheck.verify(payload).to_dict(); second = invcheck.verify(payload).to_dict()
        assert not first["is_valid"] and first == second

@given(qty=st.integers(min_value=1, max_value=20), cents=st.integers(min_value=1, max_value=9999))
def test_hypothesis_valid_invoice_property(qty, cents):
    unit = Decimal(cents) / Decimal(100)
    payload = _invoice(qty, unit)
    assert invcheck.verify(payload).is_valid
