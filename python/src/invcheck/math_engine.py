"""High-precision Decimal reconciliation engine with configurable tolerance."""

from decimal import Decimal
from typing import List
from invcheck.types import CanonicalInvoice, Severity, VerificationIssue
from invcheck.decimal_ops import round_decimal


def verify_math_integrity(invoice: CanonicalInvoice, tolerance: Decimal = Decimal("0.02"), rounding_mode: str = "HALF_UP") -> List[VerificationIssue]:
    """Reconcile line items, subtotals, tax breakdown, and grand totals."""
    issues: List[VerificationIssue] = []

    # 1. Line Items: quantity * unit_price - discount == line_total
    computed_sum = Decimal("0.0")
    for idx, item in enumerate(invoice.line_items, start=1):
        expected_line = round_decimal((item.quantity * item.unit_price) - item.discount, 2, rounding_mode)
        drift = abs(expected_line - item.line_total)
        computed_sum += item.line_total

        if drift > tolerance:
            issues.append(
                VerificationIssue(
                    rule_id="MATH-01-LINE-ITEM",
                    field=f"line_items[{idx}]",
                    severity=Severity.CRITICAL,
                    message=(
                        f"Line {idx} '{item.description}': {item.quantity} × {item.unit_price} "
                        f"- discount({item.discount}) = {expected_line}, but received {item.line_total}"
                    ),
                    expected=str(expected_line),
                    actual=str(item.line_total),
                    difference=drift
                )
            )

    computed_sum = round_decimal(computed_sum, 2, rounding_mode)

    # 2. Subtotal Reconciliation: sum(line_items) == subtotal
    if invoice.line_items and invoice.subtotal > Decimal("0.0"):
        drift_sub = abs(computed_sum - invoice.subtotal)
        if drift_sub > tolerance:
            issues.append(
                VerificationIssue(
                    rule_id="MATH-02-SUBTOTAL-SUM",
                    field="subtotal",
                    severity=Severity.CRITICAL,
                    message=f"Declared subtotal {invoice.subtotal} does not match sum of lines {computed_sum}",
                    expected=str(computed_sum),
                    actual=str(invoice.subtotal),
                    difference=drift_sub
                )
            )

    # 3. Tax bracket reconciliation: never ignore a declared multi-rate breakdown.
    computed_tax = invoice.tax_total
    if invoice.tax_brackets:
        bracket_tax = round_decimal(sum((b.get("amount", Decimal("0")) for b in invoice.tax_brackets), Decimal("0")), 2, rounding_mode)
        if abs(bracket_tax - invoice.tax_total) > tolerance:
            issues.append(VerificationIssue(
                rule_id="TAX-01-BRACKET-TOTAL", field="tax_total", severity=Severity.CRITICAL,
                message=f"Tax brackets sum to {bracket_tax}, but declared tax total is {invoice.tax_total}",
                expected=str(bracket_tax), actual=str(invoice.tax_total), difference=abs(bracket_tax - invoice.tax_total)
            ))
        computed_tax = bracket_tax

    computed_tax = round_decimal(computed_tax, 2, rounding_mode)

    # 4. Grand Total Reconciliation: subtotal + tax + shipping - discount == grand_total
    base_sub = invoice.subtotal if invoice.subtotal > Decimal("0.0") else computed_sum
    expected_grand = round_decimal(base_sub + computed_tax + invoice.shipping_amount - invoice.discount_total, 2, rounding_mode)
    drift_grand = abs(expected_grand - invoice.grand_total)

    if invoice.grand_total > Decimal("0.0") and drift_grand > tolerance:
        issues.append(
            VerificationIssue(
                rule_id="MATH-03-GRAND-TOTAL",
                field="grand_total",
                severity=Severity.CRITICAL,
                message=(
                    f"Grand total {invoice.grand_total} mismatch: base({base_sub}) + tax({invoice.tax_total}) "
                    f"+ shipping({invoice.shipping_amount}) - discount({invoice.discount_total}) = {expected_grand}"
                ),
                expected=str(expected_grand),
                actual=str(invoice.grand_total),
                difference=drift_grand
            )
        )

    # 5. Amount Due Reconciliation: grand_total - withholding - paid == due
    if invoice.amount_due is not None and invoice.grand_total > Decimal("0.0"):
        expected_due = max(Decimal("0.0"), round_decimal(invoice.grand_total - invoice.withholding_tax - invoice.retention_amount - invoice.amount_paid, 2, rounding_mode))
        drift_due = abs(expected_due - invoice.amount_due)
        if drift_due > tolerance:
            issues.append(
                VerificationIssue(
                    rule_id="MATH-04-AMOUNT-DUE",
                    field="amount_due",
                    severity=Severity.CRITICAL,
                    message=f"Amount due {invoice.amount_due} != total({invoice.grand_total}) - paid({invoice.amount_paid})",
                    expected=str(expected_due),
                    actual=str(invoice.amount_due),
                    difference=drift_due
                )
            )

    return issues
