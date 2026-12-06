"""Deterministic AP fraud heuristics; signals require human review."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any, Iterable

from .normalizer import normalize_invoice


def _number(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").casefold()).lstrip("0") or "0"


def _date(value: Any) -> date | None:
    try: return date.fromisoformat(str(value)[:10])
    except ValueError: return None


def _benford(values: list[Decimal]) -> dict[str, Any]:
    if len(values) < 20: return {"status": "insufficient_sample", "sample_size": len(values)}
    observed = [0] * 9
    for value in values:
        text = f"{abs(value):f}".lstrip("0.").replace(".", "")
        if text and text[0].isdigit() and text[0] != "0": observed[int(text[0]) - 1] += 1
    expected = [math.log10(1 + 1 / digit) for digit in range(1, 10)]
    total = sum(observed) or 1
    mad = sum(abs(observed[i] / total - expected[i]) for i in range(9)) / 9
    return {"status": "computed", "sample_size": len(values), "mad": round(mad, 6), "suspicious": mad > 0.015}


def dual_currency_check(invoice: Any) -> dict[str, Any]:
    inv = normalize_invoice(invoice); raw = inv.raw_payload or {}
    document = str(raw.get("currency", inv.currency)); tax_currency = str(raw.get("tax_currency", document))
    if tax_currency == document: return {"status": "not_applicable", "document_currency": document, "tax_currency": tax_currency}
    rate = raw.get("exchange_rate")
    if rate in (None, ""): return {"status": "missing_exchange_rate", "document_currency": document, "tax_currency": tax_currency}
    expected = (inv.tax_total * Decimal(str(rate))).quantize(Decimal("0.01"))
    reported = raw.get("tax_total_local", raw.get("tax_currency_tax_total"))
    return {"status": "valid" if reported is not None and abs(expected - Decimal(str(reported))) <= Decimal("0.02") else "mismatch", "document_currency": document, "tax_currency": tax_currency, "exchange_rate": str(rate), "expected_tax_total": str(expected), "reported_tax_total": str(reported) if reported is not None else None}


def analyze_invoice_batch(invoices: Iterable[Any], *, approval_thresholds: tuple[float, ...] = (5000, 10000, 25000), split_window_days: int = 3) -> dict[str, Any]:
    invoice_list = list(invoices); rows = [normalize_invoice(invoice) for invoice in invoice_list]; split_flags = []; collisions: dict[str, list[str]] = defaultdict(list); round_values = []
    for inv in rows:
        collisions[_number(inv.invoice_number)].append(inv.invoice_number or "")
        round_values.append(inv.grand_total)
    for index, left in enumerate(rows):
        for right in rows[index + 1:]:
            if left.supplier_name and left.supplier_name.casefold() == (right.supplier_name or "").casefold() and left.currency == right.currency:
                left_date, right_date = _date(left.invoice_date), _date(right.invoice_date)
                days = abs((left_date - right_date).days) if left_date and right_date else 999
                total = left.grand_total + right.grand_total
                if days <= split_window_days and any(left.grand_total < Decimal(str(limit)) and right.grand_total < Decimal(str(limit)) and total > Decimal(str(limit)) for limit in approval_thresholds):
                    split_flags.append({"vendor": left.supplier_name, "invoices": [left.invoice_number, right.invoice_number], "combined_amount": str(total), "reason": "approval_threshold_dodging"})
    duplicate_numbers = [{"normalized": key, "invoice_numbers": values} for key, values in collisions.items() if len(values) > 1]
    round_count = sum(int(value != 0 and value % 100 == 0) for value in round_values)
    return {"invoice_count": len(rows), "split_invoice_flags": split_flags, "invoice_number_collisions": duplicate_numbers, "round_number_ratio": round_count / len(rows) if rows else 0.0, "benford": _benford(round_values), "dual_currency": [dual_currency_check(invoice) for invoice in invoice_list]}


__all__ = ["analyze_invoice_batch", "dual_currency_check"]
