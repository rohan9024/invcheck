"""Deterministic audit receipts used by strict verification and guarded repair."""

from __future__ import annotations

import hashlib
import json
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
