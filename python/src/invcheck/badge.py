"""Cryptographic SVG/HTML integrity badge helpers."""

from __future__ import annotations

import html
from typing import Any

from .audit import sha256_json


def to_badge_svg(report_or_value: Any, *, privacy_mode: bool = False) -> str:
    payload = report_or_value.to_dict() if hasattr(report_or_value, "to_dict") else report_or_value
    digest = sha256_json(payload)[:16]
    verdict = getattr(report_or_value, "verdict", None) or (payload.get("verdict") if isinstance(payload, dict) else None) or ("PASS" if payload.get("is_valid") else "FAIL" if isinstance(payload, dict) else "UNKNOWN")
    color = "#16a34a" if verdict == "PASS" else "#dc2626" if verdict == "FAIL" else "#d97706"
    label = "privacy-redacted" if privacy_mode else f"SHA-256 {digest}"
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="260" height="32" role="img" aria-label="invcheck {html.escape(str(verdict))}"><rect width="260" height="32" rx="6" fill="{color}"/><text x="12" y="21" fill="white" font-family="sans-serif" font-size="13">invcheck {html.escape(str(verdict))} · {html.escape(label)}</text></svg>'


__all__ = ["to_badge_svg"]
