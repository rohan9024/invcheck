"""ISO 4217 minor-unit table for deterministic rounding."""
MINOR_UNITS = {"BHD": 3, "KWD": 3, "JOD": 3, "OMR": 3, "TND": 3, "JPY": 0, "KRW": 0, "CLP": 0, "VND": 0}

def minor_units(currency: str | None) -> int:
    return MINOR_UNITS.get((currency or "USD").upper(), 2)
