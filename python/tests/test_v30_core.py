from __future__ import annotations

import json
import socket
import sys

import pytest

from invcheck import verify


def test_v30_aliases_are_math_valid_without_compliance_metadata():
    result = verify({"subtotal": 300, "tax": 57, "total": 357})
    assert result.is_valid
    assert result.verdict == "PASS"
    assert result.risk_verdict == "PASS"
    assert result.invcheck_score == 100


def test_v30_wrapper_unwrap_preserves_metadata_and_provenance():
    payload = {
        "invoice": {"subtotal": 300, "tax": 57, "total": 357, "seller": "Acme"},
        "extractor_name": "fixture-extractor",
        "provenance": {"file_hash": "abc123"},
    }
    result = verify(payload)
    assert result.is_valid
    assert result.normalized_invoice is not None
    assert result.normalized_invoice.supplier_name == "Acme"
    assert result.provenance["file_hash"] == "abc123"
    assert result.provenance["wrapper_metadata"]["extractor_name"] == "fixture-extractor"
    assert result.normalized_invoice.raw_payload == payload


def test_v30_compliance_is_opt_in():
    payload = {"subtotal": 300, "tax": 57, "total": 357, "seller": "Acme"}
    assert verify(payload).verdict == "PASS"
    strict = verify(payload, compliance="eu-de")
    assert strict.verdict == "FAIL"
    assert any(issue.field == "invoice_date" for issue in strict.issues)


def test_v30_missing_total_is_indeterminate_in_both_honest_layers():
    result = verify({"subtotal": 300, "tax": 57})
    assert not result.is_valid
    assert result.verdict == "INDETERMINATE"
    assert result.risk_verdict == "REVIEW_REQUIRED"
    assert "INDETERMINATE-MISSING-TOTAL" in {issue.rule_id for issue in result.issues}


def test_v30_default_verify_and_cli_make_no_network_calls(tmp_path, monkeypatch, capsys):
    def blocked_socket(*args, **kwargs):
        raise AssertionError("network access is forbidden in core verification")

    monkeypatch.setattr(socket, "socket", blocked_socket)
    assert verify({"subtotal": 300, "tax": 57, "total": 357}).verdict == "PASS"

    invoice_path = tmp_path / "invoice.json"
    invoice_path.write_text(json.dumps({"subtotal": 300, "tax": 57, "total": 357}), encoding="utf-8")
    from invcheck.cli import main

    monkeypatch.setattr(sys, "argv", ["invcheck", "verify", str(invoice_path), "--format", "json"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 0
    assert '"verdict": "PASS"' in capsys.readouterr().out
