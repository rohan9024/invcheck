"""ISO 7064 IBAN Modulo 97, VAT, GSTIN, and Peppol BIS 3.0 / EN 16931 business rules."""

import datetime
import re
from typing import List, Optional
from invcheck.types import CanonicalInvoice, Severity, VerificationIssue


def validate_iban(iban: Optional[str]) -> bool:
    """ISO 7064 Modulo 97-10 check."""
    if not iban:
        return True
    clean = re.sub(r"[\s\-]", "", iban).upper()
    if len(clean) < 15 or len(clean) > 34:
        return False
    if not re.match(r"^[A-Z]{2}[0-9A-Z]+$", clean):
        return False
    rearranged = clean[4:] + clean[:4]
    digits = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged)
    try:
        return int(digits) % 97 == 1
    except ValueError:
        return False


def validate_eu_vat(vat: Optional[str]) -> bool:
    """Format and regex validator for EU member state VAT numbers."""
    if not vat:
        return True
    clean = re.sub(r"[\s\.\-]", "", vat).upper()
    patterns = {
        "DE": r"^DE[0-9]{9}$",
        "FR": r"^FR[0-9A-Z]{2}[0-9]{9}$",
        "IT": r"^IT[0-9]{11}$",
        "ES": r"^ES[0-9A-Z][0-9]{7}[0-9A-Z]$",
        "GB": r"^GB([0-9]{9}|[0-9]{12}|(GD|HA)[0-9]{3})$",
        "NL": r"^NL[0-9]{9}B[0-9]{2}$",
        "BE": r"^BE(0|1)[0-9]{9}$"
    }
    cc = clean[:2]
    if cc in patterns:
        return bool(re.match(patterns[cc], clean))
    return bool(re.match(r"^[A-Z]{2}[0-9A-Za-z]{2,12}$", clean))


def validate_gstin(gstin: Optional[str]) -> bool:
    """Validate 15-character Indian Goods & Services Tax Identification Number."""
    if not gstin:
        return True
    clean = re.sub(r"[\s\-]", "", gstin).upper()
    if not re.match(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$", clean):
        return False
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    total = 0
    body = clean[:14]
    for index, character in enumerate(body):
        value = alphabet.index(character)
        factor = 2 if index % 2 == 0 else 1
        product = value * factor
        total += product // 36 + product % 36
    check = (36 - (total % 36)) % 36
    return clean[14] == alphabet[check]


def _parse_date(d: Optional[str]) -> Optional[datetime.date]:
    if not d:
        return None
    s = str(d).strip()
    for fmt in ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"]:
        try:
            return datetime.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def verify_compliance(invoice: CanonicalInvoice) -> List[VerificationIssue]:
    """Audit for Peppol BIS Billing 3.0 & EN 16931 requirements."""
    issues: List[VerificationIssue] = []

    # Peppol BR-01: Identifier must exist
    if not invoice.invoice_number or not str(invoice.invoice_number).strip():
        issues.append(
            VerificationIssue(
                rule_id="PEPPOL-BR-01",
                field="invoice_number",
                severity=Severity.CRITICAL,
                message="Mandatory Invoice Number (BR-01) is missing."
            )
        )

    # Peppol BR-02: Issue date
    inv_date = _parse_date(invoice.invoice_date)
    if not inv_date:
        issues.append(
            VerificationIssue(
                rule_id="PEPPOL-BR-02",
                field="invoice_date",
                severity=Severity.CRITICAL,
                message=f"Invoice date is missing or unparseable: '{invoice.invoice_date}'"
            )
        )
    else:
        # Date sanity: No invoices dated more than 3 days in the future
        if inv_date > datetime.date.today() + datetime.timedelta(days=3):
            issues.append(
                VerificationIssue(
                    rule_id="RULE-DATE-FUTURE",
                    field="invoice_date",
                    severity=Severity.WARNING,
                    message=f"Invoice issue date '{inv_date}' is set in the future."
                )
            )

    # Peppol BR-09: Due date cannot precede issue date
    if invoice.due_date:
        due_d = _parse_date(invoice.due_date)
        if due_d and inv_date and due_d < inv_date:
            issues.append(
                VerificationIssue(
                    rule_id="PEPPOL-BR-09",
                    field="due_date",
                    severity=Severity.CRITICAL,
                    message=f"Due date ({due_d}) occurs before issue date ({inv_date})."
                )
            )

    # Supplier name check
    if not invoice.supplier_name:
        issues.append(
            VerificationIssue(
                rule_id="PEPPOL-BR-06",
                field="supplier_name",
                severity=Severity.WARNING,
                message="Supplier legal name is missing."
            )
        )

    # Bank account verification
    if invoice.supplier_iban and not validate_iban(invoice.supplier_iban):
        issues.append(
            VerificationIssue(
                rule_id="BANK-IBAN-CHECKSUM",
                field="supplier_iban",
                severity=Severity.CRITICAL,
                message=f"Supplier IBAN '{invoice.supplier_iban}' failed ISO 7064 Modulo 97 checksum."
            )
        )

    # Tax ID checks
    if invoice.supplier_vat:
        vat = invoice.supplier_vat.strip()
        if re.match(r"^[A-Z]{2}", vat) and not validate_eu_vat(vat):
            issues.append(
                VerificationIssue(
                    rule_id="TAX-EU-VAT-INVALID",
                    field="supplier_vat",
                    severity=Severity.CRITICAL,
                    message=f"VAT ID '{vat}' does not match official EU format."
                )
            )
        elif len(vat) == 15 and not validate_gstin(vat):
            issues.append(
                VerificationIssue(
                    rule_id="TAX-IN-GSTIN-INVALID",
                    field="supplier_vat",
                    severity=Severity.WARNING,
                    message=f"GSTIN '{vat}' does not match official 15-character structure."
                )
            )

    return issues
