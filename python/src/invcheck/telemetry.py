"""Dependency-free W3C PROV and OpenTelemetry-compatible report adapters."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from . import __version__


def _report_dict(report: Any) -> dict[str, Any]:
    return report.to_dict() if hasattr(report, "to_dict") else dict(report)


def to_w3c_prov(report: Any) -> dict[str, Any]:
    data = _report_dict(report); receipt = data.get("audit_receipt", {}); now = datetime.now(timezone.utc).isoformat()
    entity_id = f"urn:invcheck:invoice:{receipt.get('input_hash', 'unknown')}"
    return {"@context": {"prov": "http://www.w3.org/ns/prov#", "invcheck": "https://github.com/rohan9024/invcheck#"}, "entity": {entity_id: {"prov:value": data.get("normalized_invoice"), "invcheck:inputSha256": receipt.get("input_hash"), "invcheck:outputSha256": receipt.get("output_hash")}}, "activity": {"urn:invcheck:verification": {"prov:type": "invcheck:verification", "prov:startedAtTime": now, "invcheck:ruleset": receipt.get("ruleset_version")}}, "wasGeneratedBy": [{"prov:entity": entity_id, "prov:activity": "urn:invcheck:verification"}], "invcheck": {"version": __version__, "patches": data.get("patches", [])}}


def to_otel_attributes(report: Any) -> dict[str, Any]:
    data = _report_dict(report); receipt = data.get("audit_receipt", {})
    return {"invcheck.version": __version__, "invcheck.valid": bool(data.get("is_valid", False)), "invcheck.triage": data.get("triage"), "invcheck.pack": data.get("normalized_invoice", {}).get("compliance_profile", "generic") if isinstance(data.get("normalized_invoice"), dict) else "generic", "invcheck.error_count": len(data.get("issues", [])), "invcheck.repaired_count": len(data.get("patches", [])), "invcheck.receipt_sha256": receipt.get("output_hash")}


def record_otel_span(report: Any, tracer: Any = None) -> dict[str, Any]:
    attributes = to_otel_attributes(report)
    if tracer is not None:
        with tracer.start_as_current_span("invcheck.verify") as span:
            for key, value in attributes.items(): span.set_attribute(key, value)
    return attributes


__all__ = ["to_w3c_prov", "to_otel_attributes", "record_otel_span"]
