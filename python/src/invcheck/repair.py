"""Safe, deterministic invoice repair with dry-run JSON Patch output."""

import copy
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from typing import Any, Dict, List

from .normalizer import normalize_invoice
from .audit import sha256_json

def _round(value: Decimal, rounding: str = "half_up") -> Decimal:
    mode = ROUND_HALF_EVEN if rounding == "half_even" else ROUND_HALF_UP
    return value.quantize(Decimal("0.01"), rounding=mode)

def _patch(path: str, value: Any, old: Any, reason: str, classification: str, input_hash: str) -> List[Dict[str, Any]]:
    metadata = {"rule_id": "MATH-REPAIR", "reason": reason, "classification": classification, "confidence": 1.0 if classification == "EXACT" else 0.8, "input_hash": input_hash, "evidence_ref": path, "original_value": old, "proposed_value": value, "affected_fields": [path], "preconditions": [f"{path} == {old!r}"], "post_repair_verified": False, "rollback_patch": {"op": "replace", "path": path, "value": old}}
    return [{"op": "test", "path": path, "value": old}, {"op": "replace", "path": path, "value": value, **metadata}]

def suggest_patches(raw_input: Dict[str, Any], tolerance: float = 0.01, rounding: str = "half_up") -> List[Dict[str, Any]]:
    """Return RFC-6902-like patches without mutating the input."""
    invoice = normalize_invoice(raw_input)
    input_hash = sha256_json(raw_input)
    tol = Decimal(str(tolerance))
    patches: List[Dict[str, Any]] = []
    subtotal = Decimal("0")
    for idx, item in enumerate(invoice.line_items):
        expected = _round(item.quantity * item.unit_price - item.discount, rounding)
        subtotal += expected if abs(expected - item.line_total) > tol else item.line_total
        if abs(expected - item.line_total) > tol:
            patches.extend(_patch(f"/line_items/{idx}/line_total", str(expected), str(item.line_total), "Recalculated quantity × unit price − discount", "EXACT", input_hash))
    subtotal = _round(subtotal, rounding)
    if invoice.line_items and abs(subtotal - invoice.subtotal) > tol:
        patches.extend(_patch("/subtotal", str(subtotal), str(invoice.subtotal), "Summed verified line totals", "DERIVED", input_hash))
    expected_grand = _round(subtotal + invoice.tax_total + invoice.shipping_amount - invoice.discount_total, rounding)
    if invoice.grand_total and abs(expected_grand - invoice.grand_total) > tol:
        patches.extend(_patch("/grand_total", str(expected_grand), str(invoice.grand_total), "Reconciled subtotal + tax + shipping − discount", "DERIVED", input_hash))
    if invoice.amount_due is not None:
        expected_due = _round(invoice.grand_total - invoice.amount_paid - invoice.withholding_tax - invoice.retention_amount, rounding)
        if abs(expected_due - invoice.amount_due) > tol:
            patches.extend(_patch("/amount_due", str(expected_due), str(invoice.amount_due), "Reconciled total − amount paid", "DERIVED", input_hash))
    return patches

def apply_patches(raw_input: Dict[str, Any], patches: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Apply only explicitly supplied patches to a deep copy."""
    current_hash = sha256_json(raw_input)
    declared_hashes = {str(change["input_hash"]) for change in patches if change.get("input_hash")}
    if declared_hashes and declared_hashes != {current_hash}:
        raise ValueError("Stale patch rejected: input_hash mismatch")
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
        if change.get("op") == "test":
            current = target[int(key)] if isinstance(target, list) else target[key]
            if str(current) != str(change.get("value")):
                raise ValueError(f"Stale patch rejected at {path}")
            continue
        if isinstance(target, list): target[int(key)] = change["value"]
        else: target[key] = change["value"]
    return result

def repair_invoice(raw_input: Dict[str, Any], tolerance: float = 0.01, mode: str = "suggest", rounding: str = "half_up") -> Dict[str, Any]:
    """Return dry-run patches by default; apply only when mode='apply'."""
    if mode not in {"suggest", "apply"}:
        raise ValueError("mode must be 'suggest' or 'apply'")
    patches = suggest_patches(raw_input, tolerance, rounding)
    repaired = apply_patches(raw_input, patches) if mode == "apply" else copy.deepcopy(raw_input)
    result = {"mode": mode, "patches": patches, "repaired": repaired, "was_repaired": bool(patches)}
    if mode == "apply":
        from . import verify
        result["reverified"] = verify(repaired, tolerance=tolerance, rounding=rounding).to_dict()
    return result
