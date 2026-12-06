"""Explicit Docling integration helpers; not a Docling engine entry point."""

from __future__ import annotations

from typing import Any

from ..adapters import from_docling
from .. import verify


def verify_docling(payload: Any, **options: Any) -> Any:
    return verify(from_docling(payload), **options)


def enrich_docling(payload: Any, **options: Any) -> dict[str, Any]:
    result = verify_docling(payload, **options)
    return {"invoice": result.normalized_invoice.to_dict() if result.normalized_invoice else None, "verification": result.to_dict()}
