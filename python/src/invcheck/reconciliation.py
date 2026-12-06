"""Stateless tax-inclusive solving, document matching, and payment QR checks."""
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Iterable, List, Optional
import hashlib
import re
import base64
import json
from .normalizer import normalize_invoice

def solve_tax_inclusive(gross: Decimal, rate: Decimal, decimals: int = 2):
    net = (gross / (Decimal("1") + rate / Decimal("100"))).quantize(Decimal("1").scaleb(-decimals), rounding=ROUND_HALF_UP)
    return net, gross - net

def _unit(value: str | None) -> str:
    aliases = {"C62": "EA", "EA": "EA", "PCS": "EA", "STÜCK": "EA", "STK": "EA", "KGM": "KGM", "KG": "KGM", "HUR": "HUR", "HRS": "HUR", "HR": "HUR"}
    return aliases.get(str(value or "EA").strip().upper(), str(value or "EA").strip().upper())


def _fingerprint(invoice: Any) -> str:
    inv = normalize_invoice(invoice)
    normalized = "|".join([str(inv.supplier_name or "").strip().casefold(), str(inv.invoice_number or "").strip().casefold(), str(inv.invoice_date or ""), str(inv.grand_total), inv.currency.upper()])
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def match_documents(
    invoice: Any,
    purchase_order: Any,
    goods_receipt: Any = None,
    tolerance: Decimal = Decimal("0.01"),
    *,
    price_tolerance_pct: Decimal | float = Decimal("0"),
    price_tolerance_abs: Decimal | float | None = None,
    qty_tolerance_pct: Decimal | float = Decimal("0"),
    allow_unexpected_freight: bool = False,
    currency_mismatch_action: str = "REJECT",
    known_vendors: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    inv, po = normalize_invoice(invoice), normalize_invoice(purchase_order)
    discrepancies: List[Dict[str, Any]] = []
    review_reasons: set[str] = set()
    if inv.supplier_name and po.supplier_name and inv.supplier_name.strip().casefold() != po.supplier_name.strip().casefold():
        discrepancies.append({"code": "SUPPLIER_MISMATCH", "reason_code": "SUPPLIER_MISMATCH", "field": "supplier_name"})
    if inv.currency and po.currency and inv.currency.upper() != po.currency.upper():
        discrepancies.append({"code": "CURRENCY_MISMATCH", "reason_code": "CURRENCY_MISMATCH", "field": "currency"})
        if currency_mismatch_action.upper() == "REVIEW": review_reasons.add("CURRENCY_MISMATCH")
    if known_vendors and inv.supplier_name and inv.supplier_iban:
        allow = known_vendors.get(inv.supplier_name) or known_vendors.get(inv.supplier_name.casefold())
        if allow and inv.supplier_iban.replace(" ", "").upper() not in {str(x).replace(" ", "").upper() for x in ([allow] if isinstance(allow, str) else allow)}:
            discrepancies.append({"code": "VENDOR_IBAN_DRIFT", "reason_code": "VENDOR_IBAN_DRIFT", "field": "supplier_iban"})

    used_po: set[int] = set()
    for idx, item in enumerate(inv.line_items):
        candidates = [i for i, candidate in enumerate(po.line_items) if i not in used_po and candidate.description.strip().casefold() == item.description.strip().casefold()]
        if len(candidates) != 1:
            if idx < len(po.line_items) and idx not in used_po and not candidates:
                candidates = [idx]
            elif len(candidates) > 1:
                discrepancies.append({"code": "AMBIGUOUS_LINE_MATCH", "reason_code": "AMBIGUOUS_LINE_MATCH", "field": f"line_items[{idx}]"})
                review_reasons.add("AMBIGUOUS_LINE_MATCH")
                continue
        if not candidates or candidates[0] >= len(po.line_items):
            discrepancies.append({"code": "UNMATCHED_PO_LINE", "reason_code": "UNMATCHED_PO_LINE", "field": f"line_items[{idx}]"})
            continue
        po_idx = candidates[0]; used_po.add(po_idx); expected = po.line_items[po_idx]
        qty_delta = abs(item.quantity - expected.quantity)
        qty_allowance = max(tolerance, abs(expected.quantity) * Decimal(str(qty_tolerance_pct)) / Decimal("100"))
        if qty_delta > qty_allowance:
            discrepancies.append({"code": "QTY_EXCEEDS_GRN" if goods_receipt is not None else "QUANTITY_VARIANCE", "reason_code": "QTY_EXCEEDS_GRN" if goods_receipt is not None else "QUANTITY_VARIANCE", "field": f"line_items[{idx}].quantity", "invoice": str(item.quantity), "order": str(expected.quantity)})
        price_delta = abs(item.unit_price - expected.unit_price)
        price_allowance = Decimal(str(price_tolerance_abs)) if price_tolerance_abs is not None else tolerance
        price_allowance = max(price_allowance, abs(expected.unit_price) * Decimal(str(price_tolerance_pct)) / Decimal("100"))
        if price_delta > price_allowance:
            discrepancies.append({"code": "PRICE_VARIANCE", "reason_code": "PRICE_VARIANCE", "field": f"line_items[{idx}].unit_price", "invoice": str(item.unit_price), "order": str(expected.unit_price)})
    if len(used_po) < len(po.line_items):
        discrepancies.extend({"code": "UNMATCHED_PO_LINE", "reason_code": "UNMATCHED_PO_LINE", "field": f"purchase_order.line_items[{i}]"} for i in range(len(po.line_items)) if i not in used_po)
    if goods_receipt is not None:
        grn = normalize_invoice(goods_receipt)
        for idx, item in enumerate(inv.line_items):
            if idx >= len(grn.line_items):
                continue
            if item.quantity > grn.line_items[idx].quantity + tolerance:
                discrepancies.append({"code": "QTY_EXCEEDS_GRN", "reason_code": "QTY_EXCEEDS_GRN", "field": f"line_items[{idx}].quantity"})
    if inv.shipping_amount and not allow_unexpected_freight and not po.shipping_amount:
        discrepancies.append({"code": "UNEXPECTED_FREIGHT", "reason_code": "UNEXPECTED_FREIGHT", "field": "shipping_amount"})
    decision = "APPROVE"
    if discrepancies:
        decision = "REVIEW" if review_reasons or any(d.get("reason_code") == "AMBIGUOUS_LINE_MATCH" for d in discrepancies) else "REJECT"
    return {"matched": decision == "APPROVE", "decision": decision, "reason_codes": sorted({str(d.get("reason_code", d.get("code"))) for d in discrepancies}), "discrepancies": discrepancies, "overbilled_amount": "0.00", "invoice_fingerprint": _fingerprint(inv)}

def verify_qr_payload(payload: str, invoice: Any) -> Dict[str, Any]:
    inv = normalize_invoice(invoice); text = payload.replace("\r\n", "\n").replace("\r", "\n")
    parts = text.split("\n")
    is_epc = parts[:2] == ["BCD", "002"]
    is_swiss = text.startswith("SPC\n0200")
    if not (is_epc or is_swiss):
        try:
            decoded = base64.b64decode("".join(text.split()), validate=True)
            try:
                obj = json.loads(decoded.decode("utf-8"))
                if isinstance(obj, dict) and any(key in obj for key in ("SellerTaxNumber", "SellerName", "Irn", "DocNo", "SellerGstin")):
                    issues = []
                    total = obj.get("InvoiceTotal", obj.get("TotalInvoiceValue", obj.get("TotInvVal")))
                    if total is not None and inv.grand_total and abs(Decimal(str(total)) - inv.grand_total) > Decimal("0.02"):
                        issues.append({"code": "QR_AMOUNT_MISMATCH", "severity": "CRITICAL"})
                    return {"valid": not issues, "issues": issues, "format": "INDIA_GST" if "SellerGstin" in obj or "Irn" in obj else "ZATCA", "decoded": obj}
            except (UnicodeDecodeError, json.JSONDecodeError):
                # ZATCA is a base64 TLV payload: tag, length, UTF-8 bytes.
                cursor = 0; fields: Dict[int, str] = {}
                while cursor + 2 <= len(decoded):
                    tag, length = decoded[cursor], decoded[cursor + 1]; cursor += 2
                    if cursor + length > len(decoded): break
                    fields[tag] = decoded[cursor:cursor + length].decode("utf-8", errors="replace"); cursor += length
                if fields:
                    issues = []
                    if inv.supplier_name and fields.get(1) and inv.supplier_name.casefold() != fields[1].casefold(): issues.append({"code": "QR_VENDOR_MISMATCH", "severity": "CRITICAL"})
                    if inv.grand_total and fields.get(4):
                        try:
                            if Decimal(fields[4]) != inv.grand_total: issues.append({"code": "QR_AMOUNT_MISMATCH", "severity": "CRITICAL"})
                        except Exception: pass
                    return {"valid": not issues, "issues": issues, "format": "ZATCA", "decoded": fields}
        except Exception:
            pass
        return {"valid": False, "issues": [{"code": "QR_FORMAT_UNSUPPORTED"}]}
    iban = next((p.replace(" ", "") for p in parts if len(p.replace(" ", "")) >= 15 and p.replace(" ", "").upper()[:2].isalpha()), "")
    amount = next((p for p in parts if p and p.replace(".", "", 1).isdigit() and "." in p), None)
    issues = []
    if iban and inv.supplier_iban and iban.upper() != inv.supplier_iban.replace(" ", "").upper(): issues.append({"code": "QR_IBAN_MISMATCH", "severity": "CRITICAL"})
    if amount and inv.grand_total and Decimal(amount) != inv.grand_total: issues.append({"code": "QR_AMOUNT_MISMATCH", "severity": "CRITICAL"})
    return {"valid": not issues, "issues": issues, "format": "EPC" if is_epc else "SWISS"}
