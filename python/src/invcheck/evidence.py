"""Evidence grounding and prompt-injection guards for extractor output."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Mapping

from .normalizer import normalize_invoice


INJECTION_PATTERNS = (
    re.compile(r"\b(ignore|disregard|override|forget)\b.{0,80}\b(previous|above|invoice|payment|instructions?)\b", re.I | re.S),
    re.compile(r"\b(change|replace|send|pay|wire|transfer)\b.{0,80}\b(iban|account|bank|payee|payment)\b", re.I | re.S),
    re.compile(r"\b(system|developer|assistant)\s*:\s*", re.I),
)


def contains_prompt_injection(value: Any) -> bool:
    if isinstance(value, Mapping):
        return any(contains_prompt_injection(k) or contains_prompt_injection(v) for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return any(contains_prompt_injection(v) for v in value)
    return any(pattern.search(str(value)) for pattern in INJECTION_PATTERNS)


def _number_forms(value: Any) -> set[str]:
    text = str(value).strip()
    forms = {text, re.sub(r"[^0-9-]", "", text)}
    try:
        number = Decimal(re.sub(r"[^0-9,.-]", "", text).replace(",", "."))
        forms.update({format(number, "f"), format(number.quantize(Decimal("0.01")), "f")})
    except (InvalidOperation, ValueError):
        pass
    return {f for f in forms if f}


def _source_text(raw_text: str | None, ocr_tokens: Iterable[Any] | None) -> str:
    token_text = " ".join(
        str(token.get("text", "")) if isinstance(token, Mapping) else str(token)
        for token in (ocr_tokens or [])
    )
    return f"{raw_text or ''}\n{token_text}"


def verify_evidence_grounding(
    invoice: Any,
    *,
    raw_text: str | None = None,
    ocr_tokens: Iterable[Any] | None = None,
) -> list[dict[str, Any]]:
    """Check critical extracted values against OCR text without inventing evidence.

    Returned provenance is only copied from the invoice. Coordinates and
    confidence are never synthesized here.
    """
    normalized = invoice if hasattr(invoice, "line_items") else normalize_invoice(invoice)
    source = _source_text(raw_text, ocr_tokens)
    findings: list[dict[str, Any]] = []

    if contains_prompt_injection(getattr(normalized, "raw_payload", None) or {}):
        findings.append({"code": "PROMPT_INJECTION_SUSPECTED", "severity": "CRITICAL", "field": "raw_source_text"})

    values: list[tuple[str, Any]] = [
        ("invoice_number", normalized.invoice_number),
        ("supplier_vat", normalized.supplier_vat),
        ("supplier_iban", normalized.supplier_iban),
        ("subtotal", normalized.subtotal),
        ("tax_total", normalized.tax_total),
        ("grand_total", normalized.grand_total),
    ]
    for index, item in enumerate(normalized.line_items):
        values.extend(((f"line_items[{index}].quantity", item.quantity), (f"line_items[{index}].unit_price", item.unit_price), (f"line_items[{index}].line_total", item.line_total)))

    compact_source = re.sub(r"[^0-9A-Za-z]", "", source).casefold()
    for field, value in values:
        if value in (None, "", Decimal("0"), Decimal("0.0")):
            continue
        forms = _number_forms(value) if isinstance(value, (Decimal, int, float)) else {str(value), re.sub(r"[\s-]", "", str(value))}
        if not any(re.sub(r"[^0-9A-Za-z]", "", form).casefold() in compact_source for form in forms if form):
            findings.append({"code": "DIGIT_FUDGING_SUSPECTED", "severity": "CRITICAL", "field": field, "actual": str(value), "message": "Extracted value was not found in supplied OCR evidence."})
    return findings
