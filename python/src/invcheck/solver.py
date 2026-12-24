"""Deterministic self-healing constraint solver for OCR drifts and LLM hallucinations."""

from decimal import Decimal
from typing import Any, List, Tuple
from invcheck.types import CanonicalInvoice
from invcheck.normalizer import normalize_invoice


def solve_ocr_hypotheses(payload: Any) -> List[dict[str, Any]]:
    """Return deterministic, non-applied OCR repair hypotheses.

    The solver never mutates the invoice. Every suggestion carries a guarded
    JSON pointer patch and is classified as a hypothesis for human review.
    """
    invoice = payload if isinstance(payload, CanonicalInvoice) else normalize_invoice(payload)
    substitutions = {"8": "3", "3": "8", "0": "8", "1": "7", "7": "1", "5": "6", "6": "5", "4": "9", "9": "4"}
    hypotheses: List[dict[str, Any]] = []
    for index, item in enumerate(invoice.line_items):
        expected = (item.quantity * item.unit_price - item.discount).quantize(Decimal("0.01"))
        if expected == item.line_total.quantize(Decimal("0.01")):
            continue
        actual_text = format(item.line_total, "f")
        candidates = set()
        for position, character in enumerate(actual_text):
            replacement = substitutions.get(character)
            if replacement:
                candidates.add(actual_text[:position] + replacement + actual_text[position + 1:])
        for candidate in candidates:
            try:
                if Decimal(candidate).quantize(Decimal("0.01")) == expected:
                    hypotheses.append({"path": f"/line_items/{index}/line_total", "candidate": candidate, "classification": "HYPOTHESIS", "confidence": 0.72, "reason": "single-digit OCR confusion produces exact quantity × unit price"})
            except Exception:
                continue
        for factor in (Decimal("10"), Decimal("0.1")):
            if (item.line_total * factor).quantize(Decimal("0.01")) == expected:
                hypotheses.append({"path": f"/line_items/{index}/line_total", "candidate": str((item.line_total * factor).quantize(Decimal("0.01"))), "classification": "HYPOTHESIS", "confidence": 0.65, "reason": f"decimal shift hypothesis ({factor}×)"})
        if item.tax_rate is not None:
            net = (item.quantity * item.unit_price / (Decimal("1") + item.tax_rate / Decimal("100"))).quantize(Decimal("0.01"))
            if net == item.line_total.quantize(Decimal("0.01")):
                hypotheses.append({"path": f"/line_items/{index}/line_total", "candidate": str(net), "classification": "DERIVED", "confidence": 0.6, "reason": "tax-inclusive unit price normalized to net"})
        gross = item.quantity * item.unit_price
        if gross and Decimal("0") <= item.line_total <= gross:
            discount = (Decimal("1") - item.line_total / gross).quantize(Decimal("0.0001"))
            hypotheses.append({"path": f"/line_items/{index}/discount", "candidate": str(discount), "classification": "HYPOTHESIS", "confidence": 0.45, "reason": "implied hidden line discount reconciles extracted total"})
    return hypotheses


def solve_and_heal(invoice: CanonicalInvoice) -> Tuple[CanonicalInvoice, List[str]]:
    """Apply constraint-satisfaction heuristics to repair minor arithmetic gaps."""
    healed = CanonicalInvoice(
        invoice_number=invoice.invoice_number,
        invoice_date=invoice.invoice_date,
        due_date=invoice.due_date,
        currency=invoice.currency,
        supplier_name=invoice.supplier_name,
        supplier_vat=invoice.supplier_vat,
        supplier_iban=invoice.supplier_iban,
        customer_name=invoice.customer_name,
        customer_vat=invoice.customer_vat,
        line_items=[
            type(item)(**item.__dict__) for item in invoice.line_items
        ],
        subtotal=invoice.subtotal,
        tax_total=invoice.tax_total,
        shipping_amount=invoice.shipping_amount,
        discount_total=invoice.discount_total,
        grand_total=invoice.grand_total,
        amount_paid=invoice.amount_paid,
        amount_due=invoice.amount_due,
        withholding_tax=invoice.withholding_tax,
        retention_amount=invoice.retention_amount,
        tax_inclusive=invoice.tax_inclusive,
        tax_brackets=list(invoice.tax_brackets),
        field_evidence=dict(invoice.field_evidence),
        compliance_profile=invoice.compliance_profile,
        provenance=dict(invoice.provenance),
        provided_fields=set(invoice.provided_fields),
        raw_payload=invoice.raw_payload
    )
    fixes: List[str] = []

    # Heuristic 1: If line_total is zero but qty and price exist
    for idx, item in enumerate(healed.line_items, start=1):
        if item.line_total == Decimal("0.0") and (item.quantity * item.unit_price) > Decimal("0.0"):
            item.line_total = (item.quantity * item.unit_price) - item.discount
            fixes.append(f"Line {idx} total was missing: computed as {item.line_total}")

    # Heuristic 2: Reconcile missing subtotal from line items
    computed_subtotal = sum((i.line_total for i in healed.line_items), Decimal("0.0"))
    if healed.subtotal == Decimal("0.0") and computed_subtotal > Decimal("0.0"):
        healed.subtotal = computed_subtotal
        fixes.append(f"Subtotal was 0.0: derived from sum of line items as {computed_subtotal}")

    # Heuristic 3: Infer grand total when subtotal and tax exist
    if healed.grand_total == Decimal("0.0") and healed.subtotal > Decimal("0.0"):
        expected_total = healed.subtotal + healed.tax_total + healed.shipping_amount - healed.discount_total
        healed.grand_total = expected_total
        fixes.append(f"Grand total was missing: derived as {expected_total}")

    # Heuristic 4: Reverse-engineer tax amount if grand_total and subtotal are certain
    sub_base = healed.subtotal if healed.subtotal > Decimal("0.0") else computed_subtotal
    gap = healed.grand_total - (sub_base + healed.shipping_amount - healed.discount_total)
    if healed.tax_total == Decimal("0.0") and gap > Decimal("0.0"):
        healed.tax_total = gap
        fixes.append(f"Tax total was 0.0: inferred residual tax of {gap}")

    # Heuristic 5: Amount due resolution
    if healed.amount_due is None and healed.grand_total > Decimal("0.0"):
        healed.amount_due = max(Decimal("0.0"), healed.grand_total - healed.amount_paid)
        fixes.append(f"Amount due populated as {healed.amount_due}")

    return healed, fixes
