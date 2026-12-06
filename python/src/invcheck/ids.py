"""Offline financial and tax identifier primitives.

These validators deliberately report format/checksum status only. Registry
registration is ``unknown`` unless an explicitly supplied client is used.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Mapping

from .checksums import validate_abn, validate_iban, validate_us_ein, validate_german_vat, validate_french_vat, validate_uk_vat
from .compliance import validate_eu_vat, validate_gstin

IBAN_LENGTHS = {
    "AT": 20, "BE": 16, "BG": 22, "CH": 21, "CY": 28, "CZ": 24, "DE": 22,
    "DK": 18, "EE": 20, "ES": 24, "FI": 18, "FR": 27, "GB": 22, "GR": 27,
    "HR": 21, "HU": 28, "IE": 22, "IS": 26, "IT": 27, "LI": 21, "LT": 20,
    "LU": 20, "LV": 21, "MC": 27, "MT": 31, "NL": 18, "NO": 15, "PL": 28,
    "PT": 25, "RO": 24, "SE": 24, "SI": 19, "SK": 24, "SM": 27, "SA": 24,
}


def validate_bic(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?", value.replace(" ", "").upper()))


def validate_swiss_uid(value: str) -> bool:
    clean = re.sub(r"[.\s-]", "", value.upper())
    if not re.fullmatch(r"CHE[0-9]{9}(MWST|TVA|IVA)?", clean):
        return False
    digits = re.search(r"[0-9]{9}", clean)
    if not digits:
        return False
    nums = [int(x) for x in digits.group()]
    weights = [5, 4, 3, 2, 7, 6, 5, 4]
    check = (11 - sum(n * w for n, w in zip(nums[:8], weights)) % 11) % 11
    return check == nums[8]


def validate_luhn(value: str) -> bool:
    digits = [int(x) for x in re.sub(r"\D", "", value)]
    if not digits:
        return False
    total = 0
    parity = len(digits) % 2
    for i, digit in enumerate(digits):
        doubled = digit * 2 if i % 2 == parity else digit
        total += doubled - 9 if doubled > 9 else doubled
    return total % 10 == 0


def validate_siren(value: str) -> bool:
    return bool(re.fullmatch(r"[0-9]{9}", re.sub(r"\s", "", value))) and validate_luhn(value)


def validate_siret(value: str) -> bool:
    return bool(re.fullmatch(r"[0-9]{14}", re.sub(r"\s", "", value))) and validate_luhn(value)


def validate_cnpj(value: str) -> bool:
    clean = re.sub(r"\D", "", value)
    if len(clean) != 14 or len(set(clean)) == 1:
        return False
    def digit(body: str, weights: list[int]) -> int:
        remainder = sum(int(n) * w for n, w in zip(body, weights)) % 11
        return 0 if remainder < 2 else 11 - remainder
    return int(clean[12]) == digit(clean[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]) and int(clean[13]) == digit(clean[:13], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])


def validate_gst_pan(value: str) -> bool:
    clean = value.replace(" ", "").upper()
    return bool(re.fullmatch(r"[A-Z]{5}[0-9]{4}[A-Z]", clean))


def validate_japan_t_number(value: str) -> bool:
    clean = re.sub(r"\s", "", value.upper())
    return bool(re.fullmatch(r"T[0-9]{13}", clean))


def check_tax_id(
    value: str | None,
    country: str | None = None,
    *,
    kind: str = "vat",
    live: bool = False,
    registry_client: Callable[[str, str | None], Any] | None = None,
) -> dict[str, Any]:
    raw = value or ""
    clean = re.sub(r"[\s-]", "", raw).upper()
    normalized_kind = kind.lower()
    if normalized_kind == "iban":
        format_ok = bool(re.fullmatch(r"[A-Z]{2}[0-9A-Z]+", clean)) and (not country or clean.startswith(country.upper()))
        checksum_ok = validate_iban(clean) if format_ok else False
    elif normalized_kind in {"bic", "swift"}:
        format_ok, checksum_ok = validate_bic(clean), None
    elif normalized_kind in {"gstin", "gst"}:
        format_ok, checksum_ok = validate_gstin(clean), None
    elif normalized_kind in {"ein", "us_ein"}:
        format_ok, checksum_ok = bool(re.fullmatch(r"[0-9]{9}", clean)), validate_us_ein(clean)
    elif normalized_kind == "abn":
        format_ok, checksum_ok = bool(re.fullmatch(r"[0-9]{11}", clean)), validate_abn(clean)
    elif normalized_kind in {"siren", "siret"}:
        checker = validate_siren if normalized_kind == "siren" else validate_siret
        format_ok, checksum_ok = bool(re.fullmatch(r"[0-9]+", clean)), checker(clean)
    elif normalized_kind in {"swiss_uid", "uid"}:
        format_ok, checksum_ok = bool(re.match(r"CHE", clean)), validate_swiss_uid(clean)
    else:
        format_ok = validate_eu_vat(clean)
        if clean.startswith("DE"):
            checksum_ok = validate_german_vat(clean)
        elif clean.startswith("FR"):
            checksum_ok = validate_french_vat(clean)
        elif clean.startswith("GB"):
            checksum_ok = validate_uk_vat(clean)
        else:
            checksum_ok = None
    registered: Any = "unknown"
    if live and registry_client is not None and format_ok and (checksum_ok is not False):
        try:
            registered = registry_client(clean, country)
        except Exception:
            registered = "unknown"
    return {"value": clean, "country": country or (clean[:2] if len(clean) >= 2 else None), "format_ok": bool(format_ok), "checksum_ok": checksum_ok, "registered": registered, "status": "VALID" if format_ok and checksum_ok is not False else "INVALID"}


__all__ = ["IBAN_LENGTHS", "validate_iban", "validate_bic", "validate_swiss_uid", "validate_siren", "validate_siret", "validate_cnpj", "validate_gst_pan", "validate_japan_t_number", "check_tax_id"]
