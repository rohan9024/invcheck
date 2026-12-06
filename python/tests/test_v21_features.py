from __future__ import annotations

import json
from xml.etree import ElementTree

import invcheck
from invcheck.df import verify_dataframe
from invcheck.doctor import doctor
from invcheck.export_xml import to_cii_xml, to_ubl_xml
from invcheck.fuzz import generate_fuzz_suite
from invcheck.mcp import handle_mcp_call
from invcheck.server import _dispatch
from invcheck.telemetry import to_otel_attributes, to_w3c_prov


INVOICE = {
    "invoice_number": "V21-1", "invoice_date": "2026-01-01", "currency": "EUR", "supplier_name": "Acme <Books>",
    "supplier_iban": "DE89370400440532013000", "line_items": [{"description": "Service", "quantity": 1, "unit_price": "100.00", "line_total": "100.00"}],
    "subtotal": "100.00", "tax_total": "19.00", "grand_total": "119.00",
}


def test_xml_generators_round_trip_and_html_is_escaped():
    ubl = to_ubl_xml(INVOICE, "peppol")
    cii = to_cii_xml(INVOICE, "factur-x")
    ElementTree.fromstring(ubl); ElementTree.fromstring(cii)
    assert invcheck.check_file(ubl, pack="eu-peppol").is_valid
    assert invcheck.check_file(cii, pack="eu-de").is_valid
    page = invcheck.render_html(INVOICE)
    assert "Acme &lt;Books&gt;" in page and "<script>" not in page


def test_data_accounting_fuzz_forensics_and_telemetry():
    batch = verify_dataframe([INVOICE, {**INVOICE, "grand_total": "999.00"}])
    assert batch["rows"] == 2 and batch["invalid"] == 1
    datev = invcheck.to_datev_extf([{**INVOICE, "invoice_number": "=FORMULA"}])
    assert datev.startswith("\ufeff") and "'=FORMULA" in datev
    assert invcheck.reconcile_payouts([INVOICE], [{"reference": "V21-1", "amount": "119.00", "currency": "EUR"}])["summary"]["matched"] == 1
    suite = generate_fuzz_suite(INVOICE, 11, 42)
    assert len(suite) == 11 and suite[-1]["expected"]["expected_fault"].startswith("XML_SECURITY")
    forensic = invcheck.analyze_invoice_batch([INVOICE, {**INVOICE, "invoice_number": "V21/1", "grand_total": "4900", "invoice_date": "2026-01-02"}])
    assert forensic["invoice_number_collisions"] and forensic["benford"]["status"] == "insufficient_sample"
    report = invcheck.verify(INVOICE)
    assert to_otel_attributes(report)["invcheck.version"] == "2.1.0"
    assert "entity" in to_w3c_prov(report)


def test_skill_doctor_server_and_mcp_dispatch():
    assert doctor()["bundled_skill"] is True
    converted = _dispatch("/v1/convert", {"invoice": INVOICE, "to": "ubl", "profile": "peppol"})
    assert converted["xml"].startswith("<?xml")
    assert _dispatch("/v1/ids/check", {"value": "DE89370400440532013000", "kind": "iban"})["status"] == "VALID"
    assert handle_mcp_call("invcheck_check_id", {"value": "DE136695976", "kind": "vat"})["status"] == "VALID"
