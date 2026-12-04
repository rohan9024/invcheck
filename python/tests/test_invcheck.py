"""Comprehensive verification test suite."""

from decimal import Decimal
import json
import pytest

import invcheck
from invcheck.compliance import validate_iban, validate_eu_vat, validate_gstin


def test_standard_clean_invoice():
    data = {
        "invoice_number": "INV-2026-101",
        "invoice_date": "2026-05-15",
        "supplier_name": "Tech Corp",
        "supplier_iban": "DE89370400440532013000",
        "line_items": [
            {"description": "Compute Units", "quantity": 10, "unit_price": 5.0, "line_total": 50.0}
        ],
        "subtotal": 50.0,
        "tax_total": 9.5,
        "grand_total": 59.5
    }
    res = invcheck.verify(data)
    assert res.is_valid is True
    assert res.risk_score == 0
    assert res.critical_errors == 0


def test_math_line_item_discrepancy():
    data = {
        "invoice_number": "ERR-1",
        "invoice_date": "2026-05-15",
        "line_items": [
            {"description": "Item", "quantity": 2, "unit_price": 10.0, "line_total": 25.0}  # Expected 20
        ],
        "subtotal": 25.0,
        "grand_total": 25.0
    }
    res = invcheck.verify(data)
    assert res.is_valid is False
    assert any(i.rule_id == "MATH-01-LINE-ITEM" for i in res.issues)


def test_self_healing_solver():
    # Incomplete invoice with missing subtotal and grand total
    data = {
        "invoice_number": "HEAL-1",
        "invoice_date": "2026-05-15",
        "line_items": [
            {"description": "Item A", "quantity": 2, "unit_price": 20.0, "line_total": 40.0},
            {"description": "Item B", "quantity": 1, "unit_price": 60.0, "line_total": 60.0}
        ],
        "subtotal": 0.0,
        "tax_total": 19.0,
        "grand_total": 0.0
    }
    res = invcheck.verify(data, heal=True)
    assert res.is_valid is True
    assert res.repaired_invoice.subtotal == Decimal("100.0")
    assert res.repaired_invoice.grand_total == Decimal("119.0")
    assert len(res.fixes_applied) >= 2


def test_aws_textract_adapter():
    mock_textract = {
        "ExpenseDocuments": [
            {
                "SummaryFields": [
                    {"Type": {"Text": "INVOICE_RECEIPT_ID"}, "ValueDetection": {"Text": "TXT-99"}},
                    {"Type": {"Text": "INVOICE_RECEIPT_DATE"}, "ValueDetection": {"Text": "2026-06-01"}},
                    {"Type": {"Text": "SUBTOTAL"}, "ValueDetection": {"Text": "$100.00"}},
                    {"Type": {"Text": "TAX"}, "ValueDetection": {"Text": "$10.00"}},
                    {"Type": {"Text": "TOTAL"}, "ValueDetection": {"Text": "$110.00"}}
                ],
                "LineItemGroups": [
                    {
                        "LineItems": [
                            {
                                "LineItemExpenseFields": [
                                    {"Type": {"Text": "ITEM"}, "ValueDetection": {"Text": "Service"}},
                                    {"Type": {"Text": "QUANTITY"}, "ValueDetection": {"Text": "1"}},
                                    {"Type": {"Text": "UNIT_PRICE"}, "ValueDetection": {"Text": "100.00"}},
                                    {"Type": {"Text": "EXPENSE_ROW"}, "ValueDetection": {"Text": "100.00"}}
                                ]
                            }
                        ]
                    }
                ]
            }
        ]
    }
    res = invcheck.verify(mock_textract)
    assert res.is_valid is True


def test_facturx_xml_parsing():
    sample_xml = """<Invoice>
        <ID>INV-XML-001</ID>
        <IssueDate>2026-04-10</IssueDate>
        <LineExtensionAmount>100.00</LineExtensionAmount>
        <TaxTotalAmount>19.00</TaxTotalAmount>
        <GrandTotalAmount>119.00</GrandTotalAmount>
        <InvoiceLine>
            <Item><Name>Consulting</Name></Item>
            <InvoicedQuantity>1</InvoicedQuantity>
            <Price><PriceAmount>100.00</PriceAmount></Price>
            <LineExtensionAmount>100.00</LineExtensionAmount>
        </InvoiceLine>
    </Invoice>"""
    res = invcheck.verify(sample_xml)
    assert res.is_valid is True


def test_reflection_prompt_generation():
    data = {
        "invoice_number": "REFL-1",
        "invoice_date": "2026-01-01",
        "subtotal": 100.0,
        "grand_total": 200.0  # Mismatch
    }
    res = invcheck.verify(data)
    prompt = res.to_reflection_prompt()
    assert "CRITICAL" in prompt
    assert "grand_total" in prompt

def test_xml_security_guards():
    import pytest
    with pytest.raises(ValueError): invcheck.verify('<!DOCTYPE Invoice><Invoice/>')
    with pytest.raises(ValueError): invcheck.verify('<!ENTITY x "boom"><Invoice/>')
