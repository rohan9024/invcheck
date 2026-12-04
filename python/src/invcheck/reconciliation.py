"""Stateless tax-inclusive solving, document matching, and payment QR checks."""
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Iterable, List, Optional
from .normalizer import normalize_invoice

def solve_tax_inclusive(gross: Decimal, rate: Decimal, decimals: int = 2):
    net = (gross / (Decimal("1") + rate / Decimal("100"))).quantize(Decimal("1").scaleb(-decimals), rounding=ROUND_HALF_UP)
    return net, gross - net

def match_documents(invoice: Any, purchase_order: Any, goods_receipt: Any = None, tolerance: Decimal = Decimal("0.01")) -> Dict[str, Any]:
    inv, po = normalize_invoice(invoice), normalize_invoice(purchase_order)
    discrepancies: List[Dict[str, Any]] = []
    if inv.supplier_name and po.supplier_name and inv.supplier_name.strip().casefold() != po.supplier_name.strip().casefold():
        discrepancies.append({"code": "SUPPLIER_MISMATCH", "field": "supplier_name"})
    if inv.currency and po.currency and inv.currency.upper() != po.currency.upper():
        discrepancies.append({"code": "CURRENCY_MISMATCH", "field": "currency"})
    for idx, item in enumerate(inv.line_items):
        if idx >= len(po.line_items): discrepancies.append({"code": "PO_LINE_MISSING", "field": f"line_items[{idx}]"}); continue
        expected = po.line_items[idx]
        if abs(item.quantity - expected.quantity) > tolerance: discrepancies.append({"code": "QUANTITY_VARIANCE", "field": f"line_items[{idx}].quantity", "invoice": str(item.quantity), "order": str(expected.quantity)})
        if abs(item.unit_price - expected.unit_price) > tolerance: discrepancies.append({"code": "UNIT_PRICE_VARIANCE", "field": f"line_items[{idx}].unit_price", "invoice": str(item.unit_price), "order": str(expected.unit_price)})
    if goods_receipt is not None:
        grn = normalize_invoice(goods_receipt)
        for idx, item in enumerate(inv.line_items):
            if idx < len(grn.line_items) and item.quantity > grn.line_items[idx].quantity + tolerance:
                discrepancies.append({"code": "RECEIPT_QUANTITY_VARIANCE", "field": f"line_items[{idx}].quantity"})
    return {"matched": not discrepancies, "discrepancies": discrepancies, "overbilled_amount": "0.00"}

def verify_qr_payload(payload: str, invoice: Any) -> Dict[str, Any]:
    inv = normalize_invoice(invoice); text = payload.replace("\r\n", "\n").replace("\r", "\n")
    parts = text.split("\n")
    is_epc = parts[:2] == ["BCD", "002"]
    is_swiss = text.startswith("SPC\n0200")
    if not (is_epc or is_swiss): return {"valid": False, "issues": [{"code": "QR_FORMAT_UNSUPPORTED"}]}
    iban = next((p.replace(" ", "") for p in parts if len(p.replace(" ", "")) >= 15 and p.replace(" ", "").upper()[:2].isalpha()), "")
    amount = next((p for p in parts if p and p.replace(".", "", 1).isdigit() and "." in p), None)
    issues = []
    if iban and inv.supplier_iban and iban.upper() != inv.supplier_iban.replace(" ", "").upper(): issues.append({"code": "QR_IBAN_MISMATCH", "severity": "CRITICAL"})
    if amount and inv.grand_total and Decimal(amount) != inv.grand_total: issues.append({"code": "QR_AMOUNT_MISMATCH", "severity": "CRITICAL"})
    return {"valid": not issues, "issues": issues, "format": "EPC" if is_epc else "SWISS"}
