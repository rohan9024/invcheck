"""Fail-closed payment authorization gate with HMAC-bound tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any, MutableSet

from .audit import canonical_json
from .normalizer import normalize_invoice


class PaymentBlocked(RuntimeError):
    pass


def _b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


class InvoiceVerifier:
    def __init__(self, *, secret_key: str | bytes | None = None, memory: Any = None, policy: Any = None) -> None:
        self.secret_key = secret_key.encode() if isinstance(secret_key, str) else secret_key
        self.memory = memory
        self.policy = policy
        self.replay_store: MutableSet[str] = set()

    def verify(self, invoice: Any, **options: Any) -> Any:
        from . import verify
        return verify(invoice, **options)

    def authorize(self, invoice: Any, *, policy: Any = None, compliance: str | None = None, secret_key: str | bytes | None = None, require_human_over: float | None = None, human_approved: bool = False, expires_in: int = 900) -> dict[str, Any]:
        key = secret_key.encode() if isinstance(secret_key, str) else secret_key or self.secret_key
        if not key:
            raise PaymentBlocked("MISSING_SECRET_KEY")
        normalized = normalize_invoice(invoice)
        report = self.verify(invoice, compliance=compliance) if compliance else self.verify(invoice)
        if report.verdict != "PASS" or report.risk_verdict in {"BLOCKED", "REVIEW_REQUIRED"}:
            raise PaymentBlocked(f"VERIFICATION_{report.verdict}")
        memory_result = None
        if self.memory is not None:
            memory_result = self.memory.assess(invoice)
            actionable = [item for item in memory_result.get("reasons", []) if not (item.get("code") == "BENFORD_ANOMALY" and item.get("status") == "insufficient_sample")]
            if actionable:
                codes = ",".join(str(item.get("code")) for item in actionable)
                raise PaymentBlocked(f"MEMORY_REVIEW_REQUIRED:{codes}")
        policy_result = None
        selected_policy = policy or self.policy
        if selected_policy is not None:
            from .policy import check_policy
            policy_result = check_policy(invoice, selected_policy)
            if policy_result["blocked"]:
                raise PaymentBlocked("POLICY_BLOCKED")
        if require_human_over is not None and float(normalized.grand_total) > require_human_over and not human_approved:
            raise PaymentBlocked("HUMAN_APPROVAL_REQUIRED")
        now = int(time.time())
        payload = {
            "invoice_hash": hashlib.sha256(canonical_json(normalized.to_dict()).encode()).hexdigest(),
            "supplier_id": normalized.supplier_name or normalized.supplier_vat,
            "iban": normalized.supplier_iban,
            "amount_minor_units": str(int(round(float(normalized.grand_total) * 100))),
            "currency": normalized.currency,
            "policy_version": (policy_result or {}).get("policy_version", "none"),
            "compliance_status": compliance or normalized.compliance_profile,
            "issued_at": now,
            "expires_at": now + expires_in,
            "nonce": secrets.token_urlsafe(18),
            "human_approved": bool(human_approved),
        }
        body = _b64(canonical_json(payload).encode())
        signature = _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())
        token = f"v1.{body}.{signature}"
        return {"decision": "APPROVED", "token": token, "expires_at": payload["expires_at"], "invoice_hash": payload["invoice_hash"], "policy": policy_result, "memory": memory_result}

    def verify_authorization_token(self, token: str, invoice: Any, *, secret_key: str | bytes | None = None) -> dict[str, Any]:
        key = secret_key.encode() if isinstance(secret_key, str) else secret_key or self.secret_key
        if not key:
            raise PaymentBlocked("MISSING_SECRET_KEY")
        try:
            version, body, signature = token.split(".", 2)
            payload = json.loads(_unb64(body))
        except (ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise PaymentBlocked("INVALID_TOKEN") from exc
        expected = _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise PaymentBlocked("INVALID_SIGNATURE")
        if payload["nonce"] in self.replay_store:
            raise PaymentBlocked("TOKEN_REPLAY_DETECTED")
        if int(time.time()) >= int(payload["expires_at"]):
            raise PaymentBlocked("TOKEN_EXPIRED")
        normalized = normalize_invoice(invoice)
        actual_hash = hashlib.sha256(canonical_json(normalized.to_dict()).encode()).hexdigest()
        if actual_hash != payload["invoice_hash"]:
            raise PaymentBlocked("TOKEN_BINDING_MISMATCH")
        self.replay_store.add(payload["nonce"])
        return {"valid": True, "version": version, "claims": payload}


def verify_authorization_token(token: str, invoice: Any, *, secret_key: str | bytes, replay_store: MutableSet[str] | None = None) -> dict[str, Any]:
    verifier = InvoiceVerifier(secret_key=secret_key)
    if replay_store is not None:
        verifier.replay_store = replay_store
    return verifier.verify_authorization_token(token, invoice)


__all__ = ["InvoiceVerifier", "PaymentBlocked", "verify_authorization_token"]
