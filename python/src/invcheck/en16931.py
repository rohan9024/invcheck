"""Pure-Python EN 16931 / UBL / CII pre-flight helpers.

This module implements deterministic local checks. It is not the official
KoSIT/CEN Schematron runtime and never claims certification.
"""

from __future__ import annotations

import datetime as _dt
import json
import subprocess
from decimal import Decimal
from typing import Any, Callable, Mapping

from .normalizer import from_xml_invoice, normalize_invoice
from .types import CanonicalInvoice
from .compliance import validate_gstin


def parse_einvoice(xml: str | bytes) -> CanonicalInvoice:
    if isinstance(xml, bytes):
        xml = xml.decode("utf-8-sig", errors="strict")
    return from_xml_invoice(xml)


def _finding(rule_id: str, field: str, message: str, *, severity: str = "fatal", bt_code: str | None = None, actual: Any = None, expected: Any = None) -> dict[str, Any]:
    return {"rule_id": rule_id, "severity": severity, "bt_code": bt_code, "path": field, "actual": actual, "expected": expected, "message": message}


def validate_einvoice(invoice: Any, *, pack: str = "en16931") -> dict[str, Any]:
    """Return official-style rule ids for deterministic local pre-flight checks."""
    normalized = invoice if isinstance(invoice, CanonicalInvoice) else normalize_invoice(invoice)
    findings: list[dict[str, Any]] = []
    if not normalized.invoice_number:
        findings.append(_finding("BR-01", "invoice_number", "Invoice identifier is mandatory.", bt_code="BT-1"))
    if not normalized.invoice_date:
        findings.append(_finding("BR-02", "invoice_date", "Invoice issue date is mandatory.", bt_code="BT-2"))
    if not normalized.currency:
        findings.append(_finding("BR-05", "currency", "Invoice currency code is mandatory.", bt_code="BT-5"))
    if not normalized.supplier_name:
        findings.append(_finding("BR-06", "supplier_name", "Seller name is mandatory.", bt_code="BT-27"))
    if not normalized.line_items:
        findings.append(_finding("BR-16", "line_items", "At least one invoice line is required.", bt_code="BG-25"))
    line_sum = sum((line.line_total for line in normalized.line_items), Decimal("0"))
    if normalized.line_items and abs(line_sum - normalized.subtotal) > Decimal("0.02"):
        findings.append(_finding("BR-CO-10", "subtotal", "Invoice line net amounts do not equal the document net total.", bt_code="BT-106", actual=str(normalized.subtotal), expected=str(line_sum)))
    expected_total = normalized.subtotal + normalized.tax_total + normalized.shipping_amount - normalized.discount_total
    if normalized.grand_total and abs(expected_total - normalized.grand_total) > Decimal("0.02"):
        findings.append(_finding("BR-CO-15", "grand_total", "Tax-inclusive total does not reconcile with net, tax, charges and allowances.", bt_code="BT-112", actual=str(normalized.grand_total), expected=str(expected_total)))
    if pack in {"eu-de", "xrechnung"}:
        if not normalized.supplier_iban:
            findings.append(_finding("BR-DE-13", "supplier_iban", "German profile requires a payable bank account or payment means.", bt_code="BT-84"))
    if pack == "eu-peppol" and normalized.currency not in {"EUR", "GBP", "CHF", "USD", "INR", "CAD", "AUD", "JPY", "SEK", "DKK", "NOK", "PLN", "CZK", "HUF", "RON", "BGN", "HRK"}:
        findings.append(_finding("PEPPOL-EN16931-CL-01", "currency", "Currency must be an ISO 4217 code.", actual=normalized.currency))
    if pack == "in-gst":
        if not normalized.supplier_vat or not validate_gstin(normalized.supplier_vat):
            findings.append(_finding("IN-GST-GSTIN-01", "supplier_vat", "Supplier GSTIN is missing or failed its checksum.", bt_code="GSTIN", actual=normalized.supplier_vat))
        raw = normalized.raw_payload or {}
        if isinstance(raw, Mapping):
            if raw.get("igst") not in (None, "", 0, "0", "0.00") and (raw.get("cgst") not in (None, "", 0, "0", "0.00") or raw.get("sgst") not in (None, "", 0, "0", "0.00")):
                findings.append(_finding("IN-GST-TAX-MODE-01", "taxes", "IGST must not be combined with CGST/SGST for one supply.", actual={"cgst": raw.get("cgst"), "sgst": raw.get("sgst"), "igst": raw.get("igst")}))
    return {"is_valid": not any(f["severity"] == "fatal" for f in findings), "profile": pack, "findings": findings, "ruleset": "pure-code-en16931-2026.1", "official_validator_invoked": False}


def to_ubl_payload(invoice: Any) -> dict[str, Any]:
    normalized = invoice if isinstance(invoice, CanonicalInvoice) else normalize_invoice(invoice)
    check = validate_einvoice(normalized)
    return {"valid": check["is_valid"], "profile": normalized.compliance_profile, "invoice": normalized.to_dict(), "bt": {"BT-1": normalized.invoice_number, "BT-2": normalized.invoice_date, "BT-5": normalized.currency, "BT-27": normalized.supplier_name, "BT-106": str(normalized.subtotal), "BT-110": str(normalized.tax_total), "BT-112": str(normalized.grand_total)}, "findings": check["findings"]}


def to_cii_ready_dict(invoice: Any) -> dict[str, Any]:
    payload = to_ubl_payload(invoice)
    return {"CrossIndustryInvoice": payload["invoice"], "validation": {"valid": payload["valid"], "findings": payload["findings"]}}


def run_official_validator(invoice_xml: str | bytes, validator: Callable[[str], Any] | str | None = None, *, timeout: int = 30) -> dict[str, Any]:
    """Invoke a user-supplied KoSIT/Mustang bridge; never starts one implicitly."""
    if validator is None:
        return {"invoked": False, "official": False, "reason": "No external validator configured."}
    xml = invoice_xml.decode("utf-8") if isinstance(invoice_xml, bytes) else invoice_xml
    if callable(validator):
        return {"invoked": True, "official": True, "result": validator(xml)}
    completed = subprocess.run([validator], input=xml, text=True, capture_output=True, timeout=timeout, check=False)
    return {"invoked": True, "official": True, "returncode": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr, "valid": completed.returncode == 0}


__all__ = ["parse_einvoice", "validate_einvoice", "to_ubl_payload", "to_cii_ready_dict", "run_official_validator"]
