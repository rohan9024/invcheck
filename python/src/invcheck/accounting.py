"""DATEV EXTF export and deterministic payout reconciliation."""

from __future__ import annotations

import csv
import io
import re
from datetime import date
from decimal import Decimal
from typing import Any, Iterable, Mapping

from .normalizer import normalize_invoice


def _safe_text(value: Any) -> str:
    text = re.sub(r"[\x00-\x1f\r\n]+", " ", str(value or "")).strip().encode("ascii", "replace").decode("ascii")
    return "'" + text if text.startswith(("=", "+", "-", "@")) else text


def _date(value: Any) -> str:
    text = str(value or "")
    try: return date.fromisoformat(text[:10]).strftime("%d%m")
    except ValueError: return ""


def _tax_rate(invoice: Any) -> Decimal:
    inv = normalize_invoice(invoice)
    return (inv.tax_total / inv.subtotal * 100).quantize(Decimal("0.01")) if inv.subtotal else Decimal("0")


def _tax_key(rate: Decimal) -> str:
    if rate == Decimal("19"): return "3"
    if rate == Decimal("7"): return "2"
    if rate == Decimal("0"): return "0"
    return "40" if rate < 0 else "3"


def to_datev_extf(invoices: Iterable[Any], *, consultant_number: str = "1000", client_number: str = "10000", chart: str = "SKR03", delimiter: str = ";") -> str:
    if chart not in {"SKR03", "SKR04"}: raise ValueError("chart must be SKR03 or SKR04")
    output = io.StringIO(newline="")
    output.write("\ufeff")
    writer = csv.writer(output, delimiter=delimiter, lineterminator="\n")
    writer.writerow(["EXTF", "700", "21", "Buchungsstapel", "7", "", "", consultant_number, client_number, "", "", "", "", "EUR"])
    writer.writerow(["Umsatz", "Soll/Haben", "WKZ", "Konto", "Gegenkonto", "BU-Schlüssel", "Belegdatum", "Belegfeld 1", "Buchungstext"])
    for invoice in invoices:
        inv = normalize_invoice(invoice); rate = _tax_rate(inv); amount = f"{inv.grand_total:.2f}".replace(".", ",")
        account = "8400" if chart == "SKR03" else "4400"
        writer.writerow([amount, "S", inv.currency or "EUR", account, "10000", _tax_key(rate), _date(inv.invoice_date), _safe_text(inv.invoice_number), _safe_text(inv.supplier_name or "invcheck invoice")[:60]])
    return output.getvalue()


def reconcile_payouts(invoices: Iterable[Any], settlements: Iterable[Mapping[str, Any]], *, fee_tolerance: str | Decimal = "0.05") -> dict[str, Any]:
    tolerance = Decimal(str(fee_tolerance)); invoice_rows = []
    for invoice in invoices:
        inv = normalize_invoice(invoice); invoice_rows.append({"reference": inv.invoice_number or "", "amount": inv.grand_total, "currency": inv.currency, "invoice": inv})
    settlement_rows = [dict(row) for row in settlements]; used: set[int] = set(); matches = []
    for row in invoice_rows:
        invoice_amount = Decimal(str(row["amount"]))
        found = None
        for index, settlement in enumerate(settlement_rows):
            if index in used: continue
            reference = str(settlement.get("reference", settlement.get("invoice_number", "")))
            amount = Decimal(str(settlement.get("amount", settlement.get("net_amount", "0"))))
            currency = str(settlement.get("currency", row["currency"]))
            fee = abs(Decimal(str(settlement.get("fee", "0"))))
            if reference == row["reference"] and currency.upper() == str(row["currency"]).upper() and abs(amount + fee - invoice_amount) <= tolerance:
                found = (index, "FEE_VARIANCE" if fee else "MATCHED"); break
            if reference == row["reference"] and currency.upper() == str(row["currency"]).upper() and amount < invoice_amount:
                found = (index, "PARTIAL_PAYMENT"); break
        if found:
            used.add(found[0]); matches.append({"reference": row["reference"], "status": found[1], "invoice_amount": str(row["amount"]), "settlement": settlement_rows[found[0]]})
        else: matches.append({"reference": row["reference"], "status": "UNMATCHED_INVOICE", "invoice_amount": str(row["amount"])})
    return {"matches": matches, "unmatched_settlements": [row for index, row in enumerate(settlement_rows) if index not in used], "summary": {"matched": sum(item["status"] == "MATCHED" for item in matches), "fee_variance": sum(item["status"] == "FEE_VARIANCE" for item in matches), "partial": sum(item["status"] == "PARTIAL_PAYMENT" for item in matches)}}


__all__ = ["to_datev_extf", "reconcile_payouts"]
