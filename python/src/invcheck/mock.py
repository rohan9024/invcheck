"""Deterministic GDPR-safe invoice mock generator."""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Any


def generate_mock_invoices(country: str = "DE", count: int = 1, corrupt_ratio: float = 0.0, seed: int = 42) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    currency = {"IN": "INR", "US": "USD", "GB": "GBP", "CH": "CHF"}.get(country.upper(), "EUR")
    result: list[dict[str, Any]] = []
    for index in range(count):
        quantity = index % 3 + 1
        price = Decimal(str(rng.randint(10, 200)))
        subtotal = price * quantity
        tax = (subtotal * Decimal("0.19")).quantize(Decimal("0.01"))
        invoice = {"invoice_number": f"MOCK-{country.upper()}-{index + 1:04d}", "invoice_date": "2026-01-01", "currency": currency, "supplier_name": "Example Supplier", "line_items": [{"description": "GDPR-safe service", "quantity": quantity, "unit_price": str(price), "line_total": str(subtotal)}], "subtotal": str(subtotal), "tax_total": str(tax), "grand_total": str(subtotal + tax)}
        if rng.random() < corrupt_ratio:
            invoice["grand_total"] = str(subtotal + tax + Decimal("1.00"))
        result.append(invoice)
    return result


__all__ = ["generate_mock_invoices"]
