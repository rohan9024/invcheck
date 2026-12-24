from __future__ import annotations

import json

import pytest

import invcheck
from invcheck.audit import create_audit_bundle, verify_audit_bundle
from invcheck.html_report import render_html
from invcheck.memory import SupplierMemory
from invcheck.verifier import InvoiceVerifier, PaymentBlocked


INVOICE = {
    "invoice_number": "INV-TRUST-1",
    "invoice_date": "2026-01-01",
    "currency": "EUR",
    "supplier_name": "Example Supplier",
    "supplier_iban": "DE89370400440532013000",
    "line_items": [{"description": "Service", "quantity": 1, "unit_price": 100, "line_total": 100}],
    "subtotal": 100,
    "tax_total": 19,
    "grand_total": 119,
}


def test_evidence_graph_reconciles_and_warns_about_ground_truth() -> None:
    right = {**INVOICE, "grand_total": 120}
    result = invcheck.reconcile_extractors(INVOICE, right, name_a="ocr", name_b="vlm")
    assert result["agreement"] is False
    assert any(item["field"] == "grand_total" for item in result["disagreements"])
    assert "ground-truth" in result["warning"]
    assert result["graph"]["evidence_grounded"] is False


def test_supplier_memory_is_local_append_only_and_explainable() -> None:
    memory = SupplierMemory(":memory:")
    try:
        memory.record(INVOICE, submitted_at="2026-01-01T00:00:00Z")
        changed = {**INVOICE, "supplier_iban": "GB82WEST12345698765432", "grand_total": 400}
        assessed = memory.assess(changed)
        codes = {item["code"] for item in assessed["reasons"]}
        assert {"SUPPLIER_IBAN_CHANGED", "AMOUNT_HISTORICAL_OUTLIER"} <= codes
        assert len(memory.events("example supplier")) == 1
        assert json.loads(memory.export_json())[0]["invoice_id"] == "INV-TRUST-1"
    finally:
        memory.close()


def test_compliance_registry_and_official_bridge_fail_closed() -> None:
    assert len(invcheck.list_packs()) == 10
    official = invcheck.validate_compliance(INVOICE, standard="eu-de", validator="official")
    assert official["valid"] is False
    assert official["validator_used"] == "official"
    assert official["findings"][0]["code"] == "OFFICIAL_RUNNER_NOT_CONFIGURED"


def test_sepa_verifier_rejects_iban_or_amount_substitution() -> None:
    xml = """<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pain.001.001.03"><CstmrCdtTrfInitn><PmtInf><CdtTrfTxInf><PmtId><EndToEndId>INV-TRUST-1</EndToEndId></PmtId><Amt><InstdAmt Ccy="EUR">120.00</InstdAmt></Amt><CdtrAcct><Id><IBAN>DE89370400440532013001</IBAN></Id></CdtrAcct></CdtTrfTxInf></PmtInf></CstmrCdtTrfInitn></Document>"""
    result = invcheck.verify_sepa_pain001(xml, INVOICE)
    assert result["valid"] is False
    assert {item["code"] for item in result["findings"]} == {"PAYMENT_IBAN_SUBSTITUTION", "PAYMENT_AMOUNT_MISMATCH"}
    with pytest.raises(ValueError, match="XML_SECURITY"):
        invcheck.verify_sepa_pain001("<!DOCTYPE x><x/>", INVOICE)


def test_policy_firewall_audit_and_badge_are_fail_closed(tmp_path) -> None:
    policy = {"name": "test-policy", "version": "7", "rules": [{"id": "cap", "condition": "grand_total > 100", "severity": "critical", "action": "block"}]}
    policy_result = invcheck.check_policy(INVOICE, policy)
    assert policy_result["blocked"] is True
    assert invcheck.check_policy(INVOICE, {"rules": [{"condition": "__import__('os')", "action": "block"}]})["findings"]

    verifier = InvoiceVerifier(secret_key="test-secret")
    approved = verifier.authorize(INVOICE)
    assert approved["decision"] == "APPROVED"
    assert verifier.verify_authorization_token(approved["token"], INVOICE)["valid"] is True
    with pytest.raises(PaymentBlocked, match="TOKEN_REPLAY_DETECTED"):
        verifier.verify_authorization_token(approved["token"], INVOICE)

    bundle = tmp_path / "bundle"
    create_audit_bundle(invcheck.verify(INVOICE), bundle, secret_key="audit-secret")
    assert {path.name for path in bundle.iterdir()} == {"manifest.json", "source-hashes.json", "extraction-evidence.json", "validation-results.json", "compliance-rules.json", "policy-results.json", "repair-history.json", "approvals.json", "attestation.json"}
    assert verify_audit_bundle(bundle, secret_key="audit-secret")["status"] == "VALID"
    (bundle / "validation-results.json").write_text("tampered", encoding="utf-8")
    assert verify_audit_bundle(bundle, secret_key="audit-secret")["status"] == "TAMPERED"
    assert "SHA-256" in invcheck.to_badge_svg(invcheck.verify(INVOICE))


def test_html_privacy_and_evidence_highlights() -> None:
    report = invcheck.verify(INVOICE)
    assert report.normalized_invoice is not None
    report.normalized_invoice.field_evidence["grand_total"] = {"bounding_box": {"left": 400, "top": 200, "width": 100, "height": 30}}
    rendered = render_html(report, privacy_mode=True)
    assert "Example Supplier" not in rendered
    assert "DE89370400440532013000" not in rendered
    assert "privacy mode enabled" in rendered
    assert "evidence-highlights" in rendered
    assert "ellipse" in rendered


def test_yaml_policy_inheritance_heal_guard_and_proof_metadata() -> None:
    yaml_policy = """name: yaml-policy
version: '2'
extends: strict_eu_accounts_payable
rules:
  - id: amount-cap
    condition: grand_total > 100
    severity: warning
    action: review
"""
    loaded = invcheck.load_policy(yaml_policy)
    assert len(loaded["rules"]) == 2
    assert invcheck.check_policy(INVOICE, yaml_policy)["findings"]

    incomplete = {"line_items": [{"quantity": 2, "unit_price": 10, "line_total": 20}], "tax_total": 0}
    healed = invcheck.heal(incomplete)
    assert "llm_correction_prompt" in healed
    assert healed["invcheck_score"] >= 0

    @invcheck.guard
    def trusted() -> dict:
        return INVOICE

    assert trusted()["invoice_number"] == "INV-TRUST-1"

    @invcheck.guard
    def untrusted() -> dict:
        return {"subtotal": 1, "tax": 2}

    with pytest.raises(PermissionError, match="guard blocked"):
        untrusted()

    patches = invcheck.suggest_patches({**INVOICE, "grand_total": 120})
    repair = next(item for item in patches if item.get("op") == "replace" and item.get("path") == "/grand_total")
    assert repair["classification"] == "DERIVED"
    assert repair["original_value"] == "120"
    assert repair["rollback_patch"]["value"] == "120"
