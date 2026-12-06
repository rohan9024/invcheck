"""Structured offline-first identifier results; registry status is never inferred."""
from typing import Any, Dict, Optional
from .ids import check_tax_id as _check_tax_id

def check_tax_id(value: Optional[str], kind: str = "vat", *, country: Optional[str] = None, live: bool = False, registry_client: Any = None) -> Dict[str, Any]:
    if not value:
        return {"format_ok": False, "checksum_ok": None, "registered": "unknown", "status": "UNSUPPORTED"}
    return _check_tax_id(value, country=country, kind=kind, live=live, registry_client=registry_client)
