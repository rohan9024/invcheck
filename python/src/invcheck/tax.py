"""Offline effective-date VAT/GST rate tables.

Rates are intentionally conservative and returned as data rather than being
silently applied to invoices. Applications should select a rate and let the
compliance rules validate the invoice's declared category.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any

EU_STANDARD = {
    "AT": 20, "BE": 21, "BG": 20, "CY": 19, "CZ": 21, "DE": 19, "DK": 25,
    "EE": 24, "EL": 24, "GR": 24, "ES": 21, "FI": 25.5, "FR": 20, "HR": 25,
    "HU": 27, "IE": 23, "IT": 22, "LT": 21, "LU": 17, "LV": 21, "MT": 18,
    "NL": 21, "PL": 23, "PT": 23, "RO": 21, "SE": 25, "SI": 22, "SK": 23,
}
RATES: dict[str, dict[str, tuple[float, ...]]] = {country: {"standard": (rate,), "zero": (0.0,)} for country, rate in EU_STANDARD.items()}
RATES.update({
    "GB": {"standard": (20.0,), "reduced": (5.0,), "zero": (0.0,)},
    "CH": {"standard": (8.1,), "reduced": (2.6,), "special": (3.8,)},
    "NO": {"standard": (25.0,), "reduced": (15.0, 12.0)},
    "IN": {"standard": (18.0,), "reduced": (5.0, 12.0, 28.0), "zero": (0.0,)},
    "AU": {"standard": (10.0,), "zero": (0.0,)},
    "SG": {"standard": (9.0,)},
    "JP": {"standard": (10.0,), "reduced": (8.0,)},
    "CA": {"standard": (5.0,), "zero": (0.0,)},
})


def vat_rates(country: str, *, on: str | _dt.date | None = None) -> dict[str, tuple[float, ...]]:
    """Return the offline table for a country code.

    ``on`` is accepted for forward-compatible effective-date lookup; current
    bundled values are the table's effective 2026 baseline.
    """
    del on
    return dict(RATES.get(country.upper(), {}))


def is_known_rate(country: str, rate: Any, category: str = "standard", *, on: str | _dt.date | None = None) -> bool:
    try:
        value = float(rate)
    except (TypeError, ValueError):
        return False
    return any(abs(value - candidate) < 1e-9 for candidate in vat_rates(country, on=on).get(category, ()))


__all__ = ["RATES", "vat_rates", "is_known_rate"]
