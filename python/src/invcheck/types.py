"""Zero-dependency data structures for invcheck."""

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


@dataclass
class LineItem:
    description: str = "Line Item"
    quantity: Decimal = Decimal("1.0")
    unit_price: Decimal = Decimal("0.0")
    line_total: Decimal = Decimal("0.0")
    tax_rate: Optional[Decimal] = None
    tax_amount: Optional[Decimal] = None
    discount: Decimal = Decimal("0.0")
    source_path: Optional[str] = None
    parse_status: str = "PARSED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "description": self.description,
            "quantity": float(self.quantity),
            "unit_price": float(self.unit_price),
            "line_total": float(self.line_total),
            "tax_rate": float(self.tax_rate) if self.tax_rate is not None else None,
            "tax_amount": float(self.tax_amount) if self.tax_amount is not None else None,
            "discount": float(self.discount)
        }


@dataclass
class CanonicalInvoice:
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    currency: str = "USD"
    supplier_name: Optional[str] = None
    supplier_vat: Optional[str] = None
    supplier_iban: Optional[str] = None
    customer_name: Optional[str] = None
    customer_vat: Optional[str] = None
    line_items: List[LineItem] = field(default_factory=list)
    subtotal: Decimal = Decimal("0.0")
    tax_total: Decimal = Decimal("0.0")
    shipping_amount: Decimal = Decimal("0.0")
    discount_total: Decimal = Decimal("0.0")
    grand_total: Decimal = Decimal("0.0")
    amount_paid: Decimal = Decimal("0.0")
    amount_due: Optional[Decimal] = None
    withholding_tax: Decimal = Decimal("0.0")
    retention_amount: Decimal = Decimal("0.0")
    tax_inclusive: Optional[bool] = None
    tax_brackets: List[Dict[str, Decimal]] = field(default_factory=list)
    field_evidence: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    compliance_profile: str = "generic"
    provenance: Dict[str, Any] = field(default_factory=dict)
    raw_payload: Optional[Dict[str, Any]] = None
    # Tracks whether a value was actually supplied by the extractor.  Zero is
    # a valid amount, so truthiness cannot be used to distinguish missing data.
    provided_fields: set[str] = field(default_factory=set)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "due_date": self.due_date,
            "currency": self.currency,
            "supplier_name": self.supplier_name,
            "supplier_vat": self.supplier_vat,
            "supplier_iban": self.supplier_iban,
            "customer_name": self.customer_name,
            "customer_vat": self.customer_vat,
            "line_items": [i.to_dict() for i in self.line_items],
            "subtotal": float(self.subtotal),
            "tax_total": float(self.tax_total),
            "shipping_amount": float(self.shipping_amount),
            "discount_total": float(self.discount_total),
            "grand_total": float(self.grand_total),
            "amount_paid": float(self.amount_paid),
            "amount_due": float(self.amount_due) if self.amount_due is not None else None
            ,"withholding_tax": float(self.withholding_tax), "retention_amount": float(self.retention_amount), "tax_inclusive": self.tax_inclusive,
            "provenance": self.provenance,
            "field_evidence": self.field_evidence,
            "provided_fields": sorted(self.provided_fields),
        }


@dataclass
class VerificationIssue:
    rule_id: str
    field: str
    severity: Severity
    message: str
    expected: Optional[str] = None
    actual: Optional[str] = None
    difference: Optional[Decimal] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "field": self.field,
            "severity": self.severity.value,
            "message": self.message,
            "expected": self.expected,
            "actual": self.actual,
            "difference": float(self.difference) if self.difference is not None else None
        }


@dataclass
class VerificationResult:
    is_valid: bool
    risk_score: int
    critical_errors: int
    warnings: int
    issues: List[VerificationIssue] = field(default_factory=list)
    repaired_invoice: Optional[CanonicalInvoice] = None
    fixes_applied: List[str] = field(default_factory=list)
    patches: List[Dict[str, Any]] = field(default_factory=list)
    status_gates: Dict[str, str] = field(default_factory=dict)
    # v2 report fields are optional so the 1.x constructor/API remains valid.
    mode: str = "strict"
    triage: str = "HUMAN_ESCALATE"
    provenance: Dict[str, Any] = field(default_factory=dict)
    audit_receipt: Dict[str, Any] = field(default_factory=dict)
    normalized_invoice: Optional[CanonicalInvoice] = None
    verdict: str = "FAIL"
    risk_verdict: str = "BLOCKED"
    invcheck_score: int = 0
    money_at_risk: Dict[str, str] = field(default_factory=dict)

    @property
    def summary(self) -> str:
        status = "PASSED" if self.is_valid else "FAILED"
        return (
            f"Status: {status} | Risk Score: {self.risk_score}/100 | "
            f"Errors: {self.critical_errors} | Warnings: {self.warnings} | "
            f"Fixes Applied: {len(self.fixes_applied)}"
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "risk_score": self.risk_score,
            "critical_errors": self.critical_errors,
            "warnings": self.warnings,
            "issues": [i.to_dict() for i in self.issues],
            "fixes_applied": self.fixes_applied,
            "patches": self.patches,
            "status_gates": self.status_gates,
            "repaired_invoice": self.repaired_invoice.to_dict() if self.repaired_invoice else None,
            "mode": self.mode,
            "status": "VALID" if self.is_valid else "INVALID",
            "triage": self.triage,
            "findings": [i.to_dict() for i in self.issues],
            "provenance": self.provenance,
            "audit_receipt": self.audit_receipt,
            "normalized_invoice": self.normalized_invoice.to_dict() if self.normalized_invoice else None,
            "verdict": self.verdict,
            "risk_verdict": self.risk_verdict,
            "invcheck_score": self.invcheck_score,
            "money_at_risk": self.money_at_risk,
        }

    @property
    def findings(self) -> List[VerificationIssue]:
        return self.issues

    @property
    def status(self) -> str:
        return "VALID" if self.is_valid else "INVALID"

    @property
    def isValid(self) -> bool:
        """Small camelCase bridge for JSON/TypeScript-oriented callers."""
        return self.is_valid

    def to_reflection_prompt(self) -> str:
        """Generate structured feedback to feed back into an LLM self-correction loop."""
        if self.is_valid and not self.issues:
            return "The extracted invoice data is mathematically and legally valid."
        lines = [
            "CRITICAL: The invoice data extracted contained mathematical or compliance violations.",
            "Please review the following issues and re-extract or correct the JSON payload:"
        ]
        for issue in self.issues:
            lines.append(f"- [{issue.severity.value}] Field '{issue.field}': {issue.message}")
        if self.fixes_applied:
            lines.append("Suggested automated corrections:")
            for fix in self.fixes_applied:
                lines.append(f"  * {fix}")
        return "\n".join(lines)

    def to_llm_feedback(self) -> str:
        return self.to_reflection_prompt()

    def to_vendor_email(self, language: str = "en") -> str:
        """Draft a polite rejection/request-for-correction email; never sends it."""
        if language not in {"en", "de"}:
            raise ValueError("language must be 'en' or 'de'")
        invoice_id = self.normalized_invoice.invoice_number if self.normalized_invoice else "unknown"
        details = "\n".join(f"- {issue.field}: {issue.message}" for issue in self.issues) or "- No discrepancy details supplied."
        if language == "de":
            return f"Betreff: Bitte um Korrektur der Rechnung {invoice_id}\n\nGuten Tag,\n\nbitte prüfen Sie die folgende Rechnung. Unsere Prüfung konnte sie nicht freigeben:\n{details}\n\nBitte senden Sie eine korrigierte Rechnung oder eine Erläuterung.\n\nFreundliche Grüße"
        return f"Subject: Correction requested for invoice {invoice_id}\n\nHello,\n\nPlease review the invoice below. Our deterministic verification could not approve it:\n{details}\n\nPlease send a corrected invoice or an explanation.\n\nKind regards"


# Public v2 spelling.  It intentionally aliases the stable result object so
# callers can migrate without maintaining two incompatible report models.
VerificationReport = VerificationResult
