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
from invcheck.solver import solve_and_heal, solve_ocr_hypotheses
from invcheck.repair import suggest_patches, apply_patches, repair_invoice
from invcheck.adapters import (
    from_docling, from_markitdown, from_textract, from_azure, from_google_docai,
    from_llm, from_reducto, from_veryfi, from_mistral_ocr, normalize_document,
    register_extractor_adapter, from_extractor,
)
from invcheck.middleware import pydantic_validator, validate_extraction, to_llm_feedback
from invcheck.profiles import get_profile, PROFILES
from invcheck.reconciliation import solve_tax_inclusive, match_documents, verify_qr_payload
from invcheck.identifiers import check_tax_id
from invcheck.types import (
    CanonicalInvoice,
    LineItem,
    Severity,
    VerificationIssue,
    VerificationResult,
    VerificationReport
)
from invcheck.profiles import get_profile
from invcheck.audit import make_audit_receipt
from invcheck.evidence import contains_prompt_injection
from invcheck.ingestion import check_file, checkFile
from invcheck.heal import HealingResult, verify_with_healing
from invcheck.evidence import verify_evidence_grounding
from invcheck.en16931 import parse_einvoice, validate_einvoice, to_ubl_payload, to_cii_ready_dict, run_official_validator
from invcheck.tax import vat_rates, is_known_rate, RATES
from invcheck.ids import validate_bic, validate_swiss_uid, validate_siren, validate_siret, validate_cnpj, validate_gst_pan, validate_japan_t_number
from invcheck.hybrid import verify_hybrid_pdf

__version__ = "2.1.0"

from invcheck.export_xml import to_ubl_xml, to_cii_xml
from invcheck.html_report import render_html
from invcheck.accounting import to_datev_extf, reconcile_payouts
from invcheck.fuzz import corrupt_invoice, generate_fuzz_suite
from invcheck.forensics import analyze_invoice_batch, dual_currency_check
from invcheck.telemetry import to_w3c_prov, to_otel_attributes, record_otel_span


def verify(
    payload: Union[Dict[str, Any], str, Path],
    tolerance: Union[float, Decimal] = Decimal("0.02"),
    heal: bool = False,
    profile: str | None = None,
    compliance: str = "generic",
    rounding: str = "half_up",
    mode: str = "strict",
    known_vendors: Any = None,
    raw_source_text: str | None = None,
    ocr_tokens: Any = None,
) -> VerificationResult:
    """Verify any invoice dictionary, file, OCR JSON, or Factur-X/Peppol XML.

    Args:
        payload: Dict, JSON string, file path, or XML string.
        tolerance: Penny rounding drift threshold (default 0.02).
        heal: Auto-heal minor math drift and infer missing subtotals/totals.

    Returns:
        VerificationResult with validity status, risk score, and issues.
    """
    if mode not in {"strict", "normalize", "repair"}:
        raise ValueError("mode must be 'strict', 'normalize', or 'repair'")
    # ``heal=True`` is the stable 1.x spelling for explicit repair. Strict is
    # still the default and never mutates the caller's payload.
    if heal:
        mode = "repair"
    if profile is not None:
        get_profile(profile)
    if compliance not in {"generic", "en16931", "peppol", "xrechnung", "eu", "eu-de", "eu-fr", "eu-peppol", "in-gst"}:
        raise ValueError(f"Unknown compliance profile: {compliance}")
    if rounding not in {"half_up", "half_even"}:
        raise ValueError(f"Unknown rounding mode: {rounding}")
    dec_tolerance = Decimal(str(tolerance)) if not isinstance(tolerance, Decimal) else tolerance
    invoice = normalize_invoice(payload)
    invoice.compliance_profile = compliance

    profile_issues: List[VerificationIssue] = []
    if profile is not None:
        profile_rules = get_profile(profile)
        if profile_rules.get("requires_number") and not invoice.invoice_number:
            profile_issues.append(VerificationIssue("PROFILE-REQUIRED-NUMBER", "invoice_number", Severity.CRITICAL, f"{profile} profile requires an invoice number."))
        if profile_rules.get("requires_date") and not invoice.invoice_date:
            profile_issues.append(VerificationIssue("PROFILE-REQUIRED-DATE", "invoice_date", Severity.CRITICAL, f"{profile} profile requires an invoice date."))

    fixes_applied: List[str] = []
    repair_patches: List[Dict[str, Any]] = []
    if mode == "repair":
        repair_patches = suggest_patches(invoice.raw_payload or invoice.to_dict(), tolerance=float(dec_tolerance), rounding=rounding)
        invoice, fixes_applied = solve_and_heal(invoice)

    math_issues = verify_math_integrity(invoice, tolerance=dec_tolerance, rounding_mode=rounding.upper())
    compliance_issues = verify_compliance(invoice)
    all_issues = profile_issues + math_issues + compliance_issues
    if compliance != "generic":
        from invcheck.en16931 import validate_einvoice
        pack_result = validate_einvoice(invoice, pack=compliance)
        for finding in pack_result["findings"]:
            if finding["severity"] == "fatal":
                all_issues.append(VerificationIssue(finding["rule_id"], finding["path"], Severity.CRITICAL, finding["message"], expected=str(finding.get("expected")) if finding.get("expected") is not None else None, actual=str(finding.get("actual")) if finding.get("actual") is not None else None))

    if contains_prompt_injection(invoice.raw_payload or {}):
        all_issues.append(VerificationIssue("PROMPT_INJECTION_SUSPECTED", "raw_payload", Severity.CRITICAL, "Invoice text contains instruction-like payment or prompt-control language."))

    if known_vendors and invoice.supplier_iban:
        expected_ibans: Any = None
        if isinstance(known_vendors, dict):
            expected_ibans = known_vendors.get(invoice.supplier_name) or known_vendors.get(str(invoice.supplier_name or "").casefold())
        if expected_ibans and isinstance(expected_ibans, str):
            expected_ibans = [expected_ibans]
        if expected_ibans and invoice.supplier_iban.replace(" ", "").upper() not in {str(value).replace(" ", "").upper() for value in expected_ibans}:
            all_issues.append(VerificationIssue("VENDOR_IBAN_DRIFT", "supplier_iban", Severity.CRITICAL, "Supplier IBAN is not on the known-vendor allowlist."))

    if raw_source_text is not None or ocr_tokens is not None:
        from invcheck.evidence import verify_evidence_grounding
        for finding in verify_evidence_grounding(invoice, raw_text=raw_source_text, ocr_tokens=ocr_tokens):
            all_issues.append(VerificationIssue(finding["code"], finding.get("field", "evidence"), Severity.CRITICAL, finding.get("message", finding["code"])))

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
    result = VerificationResult(
        is_valid=(criticals == 0),
        risk_score=risk_score,
        critical_errors=criticals,
        warnings=warnings,
        issues=all_issues,
        repaired_invoice=invoice if mode == "repair" else None,
        fixes_applied=fixes_applied,
        status_gates=status_gates,
        mode=mode,
        triage=("AUTO_APPROVE" if criticals == 0 and mode != "repair" else ("AUTO_REPAIRED_REVIEW" if criticals == 0 else "HUMAN_ESCALATE")),
        provenance=dict(invoice.provenance or {}),
        normalized_invoice=invoice,
    )
    result.patches = repair_patches
    result.audit_receipt = make_audit_receipt(
        payload if not isinstance(payload, Path) else str(payload),
        invoice.to_dict(),
        rules_passed=[i.rule_id for i in all_issues if i.severity != Severity.CRITICAL],
        rules_failed=[i.rule_id for i in all_issues if i.severity == Severity.CRITICAL],
        patches_applied=result.patches,
    )
    return result


# Backward-compatible name used by the 1.0 API.
verify_invoice = verify


__all__ = [
    "verify", "verify_invoice",
    "normalize_invoice",
    "from_aws_textract", "from_docling", "from_markitdown", "from_textract", "from_azure", "from_google_docai", "from_llm", "from_reducto", "from_veryfi", "from_mistral_ocr", "normalize_document", "register_extractor_adapter", "from_extractor",
    "from_azure_doc_ai",
    "from_xml_invoice",
    "CanonicalInvoice", "VerificationReport",
    "LineItem",
    "VerificationResult",
    "VerificationIssue",
    "Severity",
    "solve_and_heal", "solve_ocr_hypotheses",
    "generate_markdown_report",
    "generate_html_report",
    "render_ascii_table",
    "get_openai_tool_schema",
    "as_langchain_tool",
    "suggest_patches", "apply_patches", "repair_invoice", "pydantic_validator", "validate_extraction", "to_llm_feedback", "get_profile", "PROFILES", "solve_tax_inclusive", "match_documents", "verify_qr_payload", "check_tax_id", "check_file", "checkFile", "HealingResult", "verify_with_healing", "verify_evidence_grounding", "parse_einvoice", "validate_einvoice", "to_ubl_payload", "to_cii_ready_dict", "run_official_validator", "verify_hybrid_pdf", "vat_rates", "is_known_rate", "RATES", "validate_bic", "validate_swiss_uid", "validate_siren", "validate_siret", "validate_cnpj", "validate_gst_pan", "validate_japan_t_number", "to_ubl_xml", "to_cii_xml", "render_html", "to_datev_extf", "reconcile_payouts", "corrupt_invoice", "generate_fuzz_suite", "analyze_invoice_batch", "dual_currency_check", "to_w3c_prov", "to_otel_attributes", "record_otel_span"
]
