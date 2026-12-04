"""Structured offline-first identifier results; registry status is never inferred."""
from typing import Any, Dict, Optional
from .compliance import validate_iban, validate_eu_vat, validate_gstin

def check_tax_id(value: Optional[str], kind: str = "vat") -> Dict[str, Any]:
    if not value: return {"format_ok": False, "checksum_ok": None, "registered": "unknown", "status": "UNSUPPORTED"}
    if kind == "iban": ok = validate_iban(value); return {"format_ok": ok, "checksum_ok": ok, "registered": "unknown", "status": "VALID" if ok else "INVALID"}
    if kind == "vat": ok = validate_eu_vat(value); return {"format_ok": ok, "checksum_ok": None, "registered": "unknown", "status": "VALID" if ok else "INVALID"}
    if kind == "gstin": ok = validate_gstin(value); return {"format_ok": ok, "checksum_ok": None, "registered": "unknown", "status": "VALID" if ok else "INVALID"}
    return {"format_ok": None, "checksum_ok": None, "registered": "unknown", "status": "UNSUPPORTED"}
