"""Deterministic self-healing constraint solver for OCR drifts and LLM hallucinations."""

from decimal import Decimal
from typing import List, Tuple
from invcheck.types import CanonicalInvoice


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