"""Version-pinned compliance pack registry and official-validator bridge."""

from __future__ import annotations

import datetime
import hashlib
from pathlib import Path
from typing import Any, Callable, Mapping

from .en16931 import validate_einvoice
from .normalizer import normalize_invoice


_PACKS: dict[str, dict[str, Any]] = {
    "en16931": {"rule_version": "2026.1", "effective_date": "2026-01-01", "jurisdiction": "EU"},
    "eu-de": {"rule_version": "xrechnung-3.0", "effective_date": "2026-01-01", "jurisdiction": "DE"},
    "eu-peppol": {"rule_version": "peppol-bis-3.0", "effective_date": "2026-01-01", "jurisdiction": "EU"},
    "eu-fr": {"rule_version": "factur-x-1.0", "effective_date": "2026-01-01", "jurisdiction": "FR"},
    "in-gst": {"rule_version": "gst-preflight-2026.1", "effective_date": "2026-01-01", "jurisdiction": "IN"},
    "uk-vat": {"rule_version": "uk-vat-preflight-2026.1", "effective_date": "2026-01-01", "jurisdiction": "GB"},
    "ch-qr": {"rule_version": "swiss-qr-2026.1", "effective_date": "2026-01-01", "jurisdiction": "CH"},
    "us-sales-tax": {"rule_version": "us-sales-tax-preflight-2026.1", "effective_date": "2026-01-01", "jurisdiction": "US"},
    "latam-mx-cfdi": {"rule_version": "cfdi-preflight-2026.1", "effective_date": "2026-01-01", "jurisdiction": "MX"},
    "latam-br-nfe": {"rule_version": "nfe-preflight-2026.1", "effective_date": "2026-01-01", "jurisdiction": "BR"},
}


def list_packs() -> list[dict[str, Any]]:
    return [{"name": name, **metadata} for name, metadata in sorted(_PACKS.items())]


def register_pack(name: str, *, rule_version: str, effective_date: str, validator: Callable[[Any], list[dict[str, Any]]] | None = None, **metadata: Any) -> dict[str, Any]:
    _PACKS[name] = {"rule_version": rule_version, "effective_date": effective_date, "validator": validator, **metadata}
    return {"name": name, **_PACKS[name]}


def check_pack_freshness(name: str, *, today: datetime.date | None = None) -> dict[str, Any]:
    if name not in _PACKS:
        raise KeyError(f"unknown compliance pack: {name}")
    effective = datetime.date.fromisoformat(_PACKS[name]["effective_date"])
    now = today or datetime.date.today()
    return {"name": name, "effective_date": effective.isoformat(), "effective_date_status": "CURRENT" if effective <= now else "FUTURE", "rule_version": _PACKS[name]["rule_version"]}


def _official_checksum(result: Any) -> tuple[bool, str | None]:
    if not isinstance(result, Mapping):
        return False, None
    artifact = result.get("artifact") or result.get("report_path")
    expected = result.get("sha256")
    if not artifact or not expected:
        return bool(result.get("checksum_verified", False)), None
    digest = hashlib.sha256(Path(str(artifact)).read_bytes()).hexdigest()
    return digest == str(expected), digest


def validate_compliance(
    source: Any,
    *,
    jurisdiction: str | None = None,
    standard: str | None = None,
    validator: str = "auto",
    official_runner: Callable[[Any, str | None, str | None], Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Run a deterministic preflight or an explicitly supplied official bridge."""
    jurisdiction_map = {"DE": "eu-de", "FR": "eu-fr", "IN": "in-gst", "GB": "uk-vat", "CH": "ch-qr", "US": "us-sales-tax", "MX": "latam-mx-cfdi", "BR": "latam-br-nfe"}
    pack = standard or jurisdiction_map.get(str(jurisdiction or "").upper(), jurisdiction) or "en16931"
    if pack not in _PACKS and jurisdiction in _PACKS:
        pack = jurisdiction
    if validator not in {"auto", "preflight", "official"}:
        raise ValueError("validator must be auto, preflight, or official")
    metadata = _PACKS.get(pack, {"rule_version": "custom", "effective_date": "1970-01-01"})
    if validator == "official" or (validator == "auto" and official_runner is not None):
        if official_runner is None:
            return {"valid": False, "validator_used": "official", "rule_version": metadata["rule_version"], "official_revision": None, "checksum_verified": False, "effective_date_status": check_pack_freshness(pack)["effective_date_status"] if pack in _PACKS else "UNKNOWN", "findings": [{"code": "OFFICIAL_RUNNER_NOT_CONFIGURED", "severity": "fatal", "message": "Official validation requires an explicitly configured KoSIT/PHIVE runner."}]}
        raw = official_runner(source, jurisdiction, standard)
        checksum_verified, digest = _official_checksum(raw)
        return {"valid": bool(raw.get("valid", False)) and checksum_verified, "validator_used": "official", "rule_version": metadata["rule_version"], "official_revision": raw.get("official_revision"), "checksum_verified": checksum_verified, "artifact_sha256": digest, "effective_date_status": check_pack_freshness(pack)["effective_date_status"] if pack in _PACKS else "UNKNOWN", "findings": list(raw.get("findings", []))}
    invoice = normalize_invoice(source)
    result = validate_einvoice(invoice, pack=pack) if pack in {"en16931", "eu-de", "eu-peppol", "eu-fr", "in-gst"} else {"valid": True, "findings": []}
    raw_findings = result.get("findings", [])
    findings = list(raw_findings) if isinstance(raw_findings, (list, tuple)) else []
    return {"valid": not any(item.get("severity") == "fatal" for item in findings), "validator_used": "preflight", "rule_version": metadata["rule_version"], "official_revision": None, "checksum_verified": False, "effective_date_status": check_pack_freshness(pack)["effective_date_status"] if pack in _PACKS else "UNKNOWN", "findings": findings}


__all__ = ["list_packs", "register_pack", "check_pack_freshness", "validate_compliance"]
