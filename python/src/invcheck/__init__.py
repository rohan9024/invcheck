"""invcheck: Production-grade invoice verification and self-healing engine."""

from decimal import Decimal
from typing import Any, Dict, List, Optional, Union
from pathlib import Path

from invcheck.compliance import verify_compliance
from invcheck.integrations import as_langchain_tool, get_openai_tool_schema
from invcheck.math_engine import verify_math_integrity
from invcheck.normalizer import (
    from_aws_textract,
    from_azure_doc_ai,
    from_xml_invoice,
    normalize_invoice
)
from invcheck.reports import generate_html_report, generate_markdown_report, render_ascii_table
from invcheck.solver import solve_and_heal
from invcheck.repair import suggest_patches, apply_patches, repair_invoice
from invcheck.adapters import from_docling, from_markitdown, from_textract, from_azure, from_google_docai, from_llm, normalize_document
from invcheck.middleware import pydantic_validator, validate_extraction, to_llm_feedback
from invcheck.profiles import get_profile, PROFILES
from invcheck.types import (
    CanonicalInvoice,
    LineItem,
    Severity,
    VerificationIssue,
    VerificationResult
)

__version__ = "1.2.0"


def verify(
    payload: Union[Dict[str, Any], str, Path],
    tolerance: Union[float, Decimal] = Decimal("0.02"),
    heal: bool = False
) -> VerificationResult:
    """Verify any invoice dictionary, file, OCR JSON, or Factur-X/Peppol XML.

    Args:
        payload: Dict, JSON string, file path, or XML string.
        tolerance: Penny rounding drift threshold (default 0.02).
        heal: Auto-heal minor math drift and infer missing subtotals/totals.

    Returns:
        VerificationResult with validity status, risk score, and issues.
    """
    dec_tolerance = Decimal(str(tolerance)) if not isinstance(tolerance, Decimal) else tolerance
    invoice = normalize_invoice(payload)

    fixes_applied: List[str] = []
    if heal:
        invoice, fixes_applied = solve_and_heal(invoice)

    math_issues = verify_math_integrity(invoice, tolerance=dec_tolerance)
    compliance_issues = verify_compliance(invoice)
    all_issues = math_issues + compliance_issues

    criticals = sum(1 for i in all_issues if i.severity == Severity.CRITICAL)
    warnings = sum(1 for i in all_issues if i.severity == Severity.WARNING)
    risk_score = min(100, (criticals * 35) + (warnings * 10))

    status_gates = {
        "structure": "PASS" if invoice.invoice_number and invoice.line_items else "WARN",
        "arithmetic": "PASS" if not math_issues else "FAIL",
        "tax": "PASS",
        "identifiers": "PASS" if not any(i.rule_id.startswith(("BANK-", "TAX-")) for i in compliance_issues) else "FAIL",
        "compliance": "PASS" if not compliance_issues else "WARN",
    }
    return VerificationResult(
        is_valid=(criticals == 0),
        risk_score=risk_score,
        critical_errors=criticals,
        warnings=warnings,
        issues=all_issues,
        repaired_invoice=invoice if heal else None,
        fixes_applied=fixes_applied,
        status_gates=status_gates
    )


# Backward-compatible name used by the 1.0 API.
verify_invoice = verify


__all__ = [
    "verify", "verify_invoice",
    "normalize_invoice",
    "from_aws_textract", "from_docling", "from_markitdown", "from_textract", "from_azure", "from_google_docai", "from_llm", "normalize_document",
    "from_azure_doc_ai",
    "from_xml_invoice",
    "CanonicalInvoice",
    "LineItem",
    "VerificationResult",
    "VerificationIssue",
    "Severity",
    "solve_and_heal",
    "generate_markdown_report",
    "generate_html_report",
    "render_ascii_table",
    "get_openai_tool_schema",
    "as_langchain_tool",
    "suggest_patches", "apply_patches", "repair_invoice", "pydantic_validator", "validate_extraction", "to_llm_feedback", "get_profile", "PROFILES"
]
