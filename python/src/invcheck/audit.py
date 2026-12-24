"""Deterministic audit receipts used by strict verification and guarded repair."""

from __future__ import annotations

import hashlib
import json
import hmac
from pathlib import Path
from typing import Any, Iterable, Mapping


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def make_audit_receipt(
    input_value: Any,
    output_value: Any,
    *,
    rules_passed: Iterable[str] = (),
    rules_failed: Iterable[str] = (),
    patches_applied: Iterable[Mapping[str, Any]] = (),
    ruleset_version: str = "invcheck-en16931-2026.1",
    policy_version: str = "strict-1",
) -> dict[str, Any]:
    """Return a stable, JSON-serializable SHA-256 receipt.

    The receipt hashes canonical JSON, never object ids or repr output.  It is
    therefore suitable for storing alongside an AP decision or replay test.
    """
    return {
        "algorithm": "SHA-256",
        "input_hash": sha256_json(input_value),
        "output_hash": sha256_json(output_value),
        "ruleset_version": ruleset_version,
        "policy_version": policy_version,
        "rules_passed": sorted(set(rules_passed)),
        "rules_failed": sorted(set(rules_failed)),
        "patches_applied": list(patches_applied),
    }


def create_audit_bundle(report_or_dir: Any, out_dir: str | Path, *, secret_key: str | bytes | None = None, privacy_mode: bool = False) -> dict[str, Any]:
    """Write a portable, hash-manifested audit bundle without network access."""
    destination = Path(out_dir)
    destination.mkdir(parents=True, exist_ok=True)
    payload = report_or_dir.to_dict() if hasattr(report_or_dir, "to_dict") else report_or_dir
    if privacy_mode and isinstance(payload, dict):
        payload = dict(payload)
        payload.pop("provenance", None)
    files = {
        "validation-results.json": payload,
        "source-hashes.json": {"source": sha256_json(payload)},
        "extraction-evidence.json": payload.get("provenance", {}) if isinstance(payload, dict) else {},
        "compliance-rules.json": {"ruleset": payload.get("status_gates", {}) if isinstance(payload, dict) else {}},
        "policy-results.json": {"policy": payload.get("policy", {}) if isinstance(payload, dict) else {}},
        "repair-history.json": {"patches": payload.get("patches", []) if isinstance(payload, dict) else []},
        "approvals.json": [],
        "attestation.json": {"algorithm": "SHA-256", "bundle_format": "invcheck-audit-bundle-v1"},
    }
    hashes: dict[str, str] = {}
    for name, value in files.items():
        content = canonical_json(value).encode("utf-8")
        (destination / name).write_bytes(content)
        hashes[name] = hashlib.sha256(content).hexdigest()
    manifest = {"format": "invcheck-audit-bundle-v1", "files": hashes, "tree_hash": sha256_json(hashes), "privacy_mode": privacy_mode}
    if secret_key:
        key = secret_key.encode() if isinstance(secret_key, str) else secret_key
        manifest["hmac_sha256"] = hmac.new(key, canonical_json(manifest).encode(), hashlib.sha256).hexdigest()
    (destination / "manifest.json").write_text(canonical_json(manifest), encoding="utf-8")
    return manifest


def verify_audit_bundle(bundle_dir: str | Path, *, secret_key: str | bytes | None = None) -> dict[str, Any]:
    destination = Path(bundle_dir)
    manifest_path = destination / "manifest.json"
    if not manifest_path.exists():
        return {"status": "TAMPERED", "valid": False, "reason": "manifest.json is missing"}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    findings: list[dict[str, Any]] = []
    for name, expected in manifest.get("files", {}).items():
        path = destination / name
        actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
        if actual != expected:
            findings.append({"code": "AUDIT_FILE_HASH_MISMATCH", "file": name, "expected": expected, "actual": actual})
    signature_invalid = False
    if secret_key and manifest.get("hmac_sha256"):
        key = secret_key.encode() if isinstance(secret_key, str) else secret_key
        unsigned = dict(manifest)
        signature = unsigned.pop("hmac_sha256")
        valid_signature = hmac.compare_digest(signature, hmac.new(key, canonical_json(unsigned).encode(), hashlib.sha256).hexdigest())
        if not valid_signature:
            findings.append({"code": "INVALID_SIGNATURE"})
            signature_invalid = True
    return {"status": "INVALID_SIGNATURE" if signature_invalid else "VALID" if not findings else "TAMPERED", "valid": not findings, "findings": findings, "tree_hash": manifest.get("tree_hash")}
