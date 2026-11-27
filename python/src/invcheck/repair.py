"""Safe, deterministic invoice repair with dry-run JSON Patch output."""

import copy
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List

from .normalizer import normalize_invoice

def _round(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def _patch(path: str, value: Any, old: Any, reason: str, classification: str) -> Dict[str, Any]:
    return {"op": "replace", "path": path, "value": value, "old_value": old, "reason": reason, "classification": classification}

def suggest_patches(raw_input: Dict[str, Any], tolerance: float = 0.01) -> List[Dict[str, Any]]:
    """Return RFC-6902-like patches without mutating the input."""
    invoice = normalize_invoice(raw_input)
    tol = Decimal(str(tolerance))
    patches: List[Dict[str, Any]] = []
    subtotal = Decimal("0")
    for idx, item in enumerate(invoice.line_items):
        expected = _round(item.quantity * item.unit_price - item.discount)
        subtotal += expected if abs(expected - item.line_total) > tol else item.line_total
        if abs(expected - item.line_total) > tol:
            patches.append(_patch(f"/line_items/{idx}/line_total", str(expected), str(item.line_total), "Recalculated quantity × unit price − discount", "EXACT"))
    subtotal = _round(subtotal)
    if invoice.line_items and abs(subtotal - invoice.subtotal) > tol:
        patches.append(_patch("/subtotal", str(subtotal), str(invoice.subtotal), "Summed verified line totals", "DERIVED"))
    expected_grand = _round(subtotal + invoice.tax_total + invoice.shipping_amount - invoice.discount_total)
    if invoice.grand_total and abs(expected_grand - invoice.grand_total) > tol:
        patches.append(_patch("/grand_total", str(expected_grand), str(invoice.grand_total), "Reconciled subtotal + tax + shipping − discount", "DERIVED"))
    if invoice.amount_due is not None:
        expected_due = _round(invoice.grand_total - invoice.amount_paid)
        if abs(expected_due - invoice.amount_due) > tol:
            patches.append(_patch("/amount_due", str(expected_due), str(invoice.amount_due), "Reconciled total − amount paid", "DERIVED"))
    return patches

def apply_patches(raw_input: Dict[str, Any], patches: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Apply only explicitly supplied patches to a deep copy."""
    result = copy.deepcopy(raw_input)
    for change in patches:
        path = change["path"]
        if not path.startswith("/"):
            raise ValueError(f"Invalid JSON pointer: {path}")
        parts = [p.replace("~1", "/").replace("~0", "~") for p in path[1:].split("/")]
        target: Any = result
        for part in parts[:-1]:
            target = target[int(part)] if isinstance(target, list) else target[part]
        key = parts[-1]
        if isinstance(target, list): target[int(key)] = change["value"]
        else: target[key] = change["value"]
    return result

def repair_invoice(raw_input: Dict[str, Any], tolerance: float = 0.01, mode: str = "suggest") -> Dict[str, Any]:
    """Return dry-run patches by default; apply only when mode='apply'."""
    if mode not in {"suggest", "apply"}:
        raise ValueError("mode must be 'suggest' or 'apply'")
    patches = suggest_patches(raw_input, tolerance)
    repaired = apply_patches(raw_input, patches) if mode == "apply" else copy.deepcopy(raw_input)
    return {"mode": mode, "patches": patches, "repaired": repaired, "was_repaired": bool(patches)}
