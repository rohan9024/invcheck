from __future__ import annotations

import base64
import io
import json
import subprocess
import sys
import types
import zlib
from pathlib import Path
from xml.etree import ElementTree

import invcheck
from invcheck.benchmark import run_builtin_benchmark
from invcheck.mcp import handle_mcp_call
from invcheck.plugins import markitdown


def invoice_xml() -> str:
    return """<Invoice><ID>HARD-1</ID><IssueDate>2026-01-01</IssueDate><DocumentCurrencyCode>EUR</DocumentCurrencyCode><RegistrationName>Acme</RegistrationName><IBANID>DE89370400440532013000</IBANID><LineExtensionAmount>20.00</LineExtensionAmount><TaxTotalAmount>3.80</TaxTotalAmount><GrandTotalAmount>23.80</GrandTotalAmount><InvoiceLine><Name>Widget</Name><InvoicedQuantity>2</InvoicedQuantity><PriceAmount>10.00</PriceAmount><LineExtensionAmount>20.00</LineExtensionAmount></InvoiceLine></Invoice>"""


def minimal_pdf(xml: str) -> bytes:
    stream = zlib.compress(xml.encode("utf-8"))
    return b"%PDF-1.7\n1 0 obj\n<< /Type /Filespec /F (factur-x.xml) /Filter /FlateDecode >>\nstream\n" + stream + b"\nendstream\nendobj\n%%EOF"


def test_wheel_safe_benchmark_and_pdf_ingestion():
    benchmark = run_builtin_benchmark()
    assert benchmark["cases"] == 500
    assert benchmark["false_positive"] == 0
    report = invcheck.check_file(minimal_pdf(invoice_xml()))
    assert report.is_valid
    assert report.normalized_invoice.invoice_number == "HARD-1"


def test_hybrid_cross_audit_detects_visual_tampering():
    visual = {"invoice_number": "HARD-1", "invoice_date": "2026-01-01", "supplier_name": "Acme", "supplier_iban": "DE89370400440532013000", "subtotal": "20.00", "tax_total": "3.80", "grand_total": "23.80", "line_items": [{"description": "Widget", "quantity": 2, "unit_price": "10.00", "line_total": "20.00"}]}
    assert invcheck.verify_hybrid_pdf(minimal_pdf(invoice_xml()), visual_invoice=visual)["is_valid"]
    tampered = {**visual, "supplier_iban": "DE89370400440532013001", "grand_total": "99.00", "invoice_number": "HARD-9"}
    result = invcheck.verify_hybrid_pdf(minimal_pdf(invoice_xml()), visual_invoice=tampered)
    assert not result["is_valid"]
    assert {issue["code"] for issue in result["issues"]} >= {"HYBRID_SUPPLIER_IBAN_MISMATCH", "HYBRID_GRAND_TOTAL_MISMATCH", "HYBRID_INVOICE_NUMBER_MISMATCH"}


def test_pack_rules_adapters_and_evidence():
    valid = {"invoice_number": "GST-1", "invoice_date": "2026-01-01", "supplier_name": "Acme", "supplier_vat": "29ABCDE1234F1Z3", "line_items": [{"description": "Service", "quantity": 1, "unit_price": "100.00", "line_total": "100.00"}], "subtotal": "100.00", "tax_total": "18.00", "grand_total": "118.00", "cgst": "9.00", "sgst": "9.00"}
    assert invcheck.validate_einvoice(valid, pack="in-gst")["is_valid"]
    bad = {**valid, "igst": "18.00"}
    assert any(item["rule_id"] == "IN-GST-TAX-MODE-01" for item in invcheck.validate_einvoice(bad, pack="in-gst")["findings"])
    assert invcheck.from_docling({"invoice": valid}).line_items
    assert invcheck.from_markitdown(json.dumps(valid)).line_items
    assert invcheck.from_textract({"ExpenseDocuments": [{"SummaryFields": [], "LineItemGroups": []}]}).line_items == []
    assert invcheck.from_azure({"documents": [{"fields": {"InvoiceId": {"value": "A"}}}]}).invoice_number == "A"
    assert invcheck.from_google_docai({"entities": [{"type": "invoice_id", "mentionText": "G-1"}]}).invoice_number == "G-1"
    assert invcheck.from_reducto({"invoice": valid}).invoice_number == "GST-1"
    assert invcheck.from_veryfi(valid).invoice_number == "GST-1"
    assert invcheck.from_mistral_ocr(valid).invoice_number == "GST-1"
    findings = invcheck.verify_evidence_grounding(valid, raw_text="Invoice GST-1 total 100.00 tax 18.00")[0:]
    assert any(item["code"] == "DIGIT_FUDGING_SUSPECTED" for item in findings)


def test_guarded_hypotheses_ids_qr_and_mcp():
    raw = {"invoice_number": "R-1", "invoice_date": "2026-01-01", "line_items": [{"quantity": 1, "unit_price": "10.30", "line_total": "10.80"}], "subtotal": "10.80", "tax_total": "0", "grand_total": "10.80"}
    hypotheses = invcheck.solve_ocr_hypotheses(raw)
    assert hypotheses and all("classification" in item for item in hypotheses)
    patches = invcheck.suggest_patches({**raw, "line_items": [{"quantity": 2, "unit_price": "10.00", "line_total": "19.00"}], "subtotal": "19.00", "grand_total": "19.00"})
    assert patches
    stale = {**raw, "subtotal": "999.00"}
    try:
        invcheck.apply_patches(stale, patches)
    except ValueError as exc:
        assert "Stale patch" in str(exc)
    else:
        raise AssertionError("stale patch was accepted")
    assert invcheck.check_tax_id("DE136695976", "vat")["status"] == "VALID"
    epc = "BCD\n002\n1\nSCT\nCOBADEFFXXX\nAcme\nDE89370400440532013000\nEUR23.80\n\nInvoice HARD-1"
    qr_invoice = {"supplier_iban": "DE89370400440532013000", "grand_total": "23.80"}
    assert invcheck.verify_qr_payload(epc, qr_invoice)["valid"]
    dispatched = handle_mcp_call("invcheck_check_id", {"value": "DE136695976", "kind": "vat"})
    assert dispatched["status"] == "VALID"


def test_global_id_check_digits_and_payment_identifiers():
    eu_ibans = {
        "AT611904300234573201", "BE68539007547034", "BG80BNBG96611020345678",
        "HR1210010051863000160", "CY17002001280000001200527600", "CZ6508000000192000145399",
        "DK5000400440116243", "EE382200221020145685", "FI2112345600000785",
        "FR1420041010050500013M02606", "DE89370400440532013000", "GR1601101250000000012300695",
        "HU42117730161111101800000000", "IE29AIBK93115212345678", "IT60X0542811101000000123456",
        "LV80BANK0000435195001", "LT121000011101001000", "LU280019400644750000",
        "MT84MALT011000012345MTLCAST001S", "NL91ABNA0417164300", "PL10105000997603123456789123",
        "PT50000201231234567890154", "RO49AAAA1B31007593840000", "SK8975000000000012345671",
        "ES9121000418450200051332", "SE3550000000054910000003", "GB82WEST12345698765432",
    }
    assert len(eu_ibans) == 27
    for iban in eu_ibans:
        assert invcheck.check_tax_id(iban, "iban")["status"] == "VALID"
        corrupted = iban[:-1] + ("0" if iban[-1] != "0" else "1")
        assert invcheck.check_tax_id(corrupted, "iban")["status"] == "INVALID"
    assert invcheck.validate_bic("COBADEFFXXX")
    assert not invcheck.validate_bic("COBADEFFXX!")
    assert invcheck.validate_swiss_uid("CHE-116.281.710 MWST")
    assert not invcheck.validate_swiss_uid("CHE-116.281.711 MWST")
    assert invcheck.validate_siren("552100554")
    assert invcheck.validate_siret("73282932000074")
    assert invcheck.validate_cnpj("11.222.333/0001-81")
    assert not invcheck.validate_cnpj("11.222.333/0001-80")
    assert invcheck.check_tax_id("51824753556", "abn")["status"] == "VALID"
    assert invcheck.check_tax_id("123456789", "ein")["status"] == "VALID"
    assert invcheck.check_tax_id("29ABCDE1234F1Z3", "gstin")["status"] == "VALID"
    assert invcheck.check_tax_id("ABCDE1234F", "gstin")["status"] == "INVALID"
    assert invcheck.validate_gst_pan("ABCDE1234F")
    assert invcheck.validate_japan_t_number("T1234567890123")


def test_profiles_matching_healing_and_lazy_integrations():
    valid = {
        "invoice_number": "FLOW-1", "invoice_date": "2026-01-01", "supplier_name": "Acme",
        "supplier_iban": "DE89370400440532013000", "currency": "EUR",
        "line_items": [{"description": "Service", "quantity": 1, "unit_price": "10.00", "line_total": "10.00", "unit": "C62"}],
        "subtotal": "10.00", "tax_total": "0.00", "grand_total": "10.00",
    }
    for pack in ("en16931", "eu-de", "eu-fr", "eu-peppol"):
        assert invcheck.validate_einvoice(valid, pack=pack)["is_valid"]
    assert not invcheck.validate_einvoice({**valid, "supplier_iban": ""}, pack="eu-de")["is_valid"]
    assert invcheck.to_ubl_payload(valid)["bt"]["BT-112"] == "10.00"
    assert invcheck.to_cii_ready_dict(valid)["validation"]["valid"]
    po = {**valid, "line_items": [{**valid["line_items"][0], "unit": "EA"}]}
    grn = {**valid, "line_items": [{**valid["line_items"][0], "quantity": 1}]}
    assert invcheck.match_documents(valid, po, grn)["matched"]
    assert invcheck.match_documents({**valid, "line_items": [{**valid["line_items"][0], "quantity": 2}]}, po, grn)["decision"] == "REJECT"

    attempts = []
    bad = {**valid, "grand_total": "11.00"}
    def extract(feedback: str = ""):
        attempts.append(feedback)
        return bad if len(attempts) == 1 else valid
    healed = invcheck.verify_with_healing(extract, max_attempts=2)
    assert healed.is_valid and len(healed.attempts) == 2

    from invcheck.integrations import get_openai_tool_schema
    from invcheck.integrations.crewai import InvCheckCrewTool
    from invcheck.integrations.instructor import instructor_validator, patch_retry_hook
    from invcheck.integrations.langchain import InvCheckMatchTool, InvCheckVerifyTool, invcheck_node
    from invcheck.integrations.llamaindex import InvCheckDocumentPostprocessor, InvCheckToolSpec
    from invcheck.integrations.pydantic_ai import pydantic_ai_validator
    assert get_openai_tool_schema()["function"]["name"] == "verify_invoice"
    assert InvCheckCrewTool().run(valid)["is_valid"]
    assert InvCheckVerifyTool().invoke(valid)["is_valid"]
    assert InvCheckMatchTool().invoke({"invoice": valid, "purchase_order": po})["matched"]
    assert invcheck_node({"invoice": valid})["invcheck"]["is_valid"]
    assert InvCheckDocumentPostprocessor().postprocess_nodes([valid])[0]["invcheck"]["is_valid"]
    assert InvCheckToolSpec().verify_invoice(valid)["is_valid"]
    assert instructor_validator()(valid) is valid
    assert patch_retry_hook(valid)["ok"]
    assert pydantic_ai_validator()(valid) is valid


def test_markitdown_contract_and_stream_restore(monkeypatch):
    class Converter:
        pass

    class Result:
        def __init__(self, markdown): self.markdown = markdown

    fake_module = types.ModuleType("markitdown")
    fake_module.DocumentConverter = Converter
    fake_module.DocumentConverterResult = Result
    monkeypatch.setitem(sys.modules, "markitdown", fake_module)
    host = types.SimpleNamespace(register_converter=lambda converter: setattr(host, "converter", converter))
    converter = markitdown.register_converters(host)
    stream = io.BytesIO(b'{"invoice_number":"M-1","invoice_date":"2026-01-01"}')
    assert converter.accepts(stream, {"filename": "invoice.json"})
    assert stream.tell() == 0
    converted = converter.convert(stream, {"filename": "invoice.json"})
    assert "invcheck verification" in converted.markdown
    assert stream.tell() == 0


def test_cli_scan_formats_are_machine_readable(tmp_path):
    (tmp_path / "valid.json").write_text(json.dumps({"invoice_number": "C-1", "invoice_date": "2026-01-01", "line_items": [{"quantity": 1, "unit_price": "1.00", "line_total": "1.00"}], "subtotal": "1.00", "tax_total": "0", "grand_total": "1.00"}), encoding="utf-8")
    for output_format in ("sarif", "junit", "csv"):
        completed = subprocess.run([sys.executable, "-m", "invcheck.cli", "scan", str(tmp_path), "--format", output_format], capture_output=True, text=True, check=True)
        if output_format == "sarif":
            assert json.loads(completed.stdout)["version"] == "2.1.0"
        elif output_format == "junit":
            assert ElementTree.fromstring(completed.stdout).tag == "testsuite"
        else:
            assert completed.stdout.splitlines()[0].startswith("document,valid")
