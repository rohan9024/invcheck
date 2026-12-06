"""Docling enrichment hook; the Docling package remains optional."""

from __future__ import annotations

from typing import Any

from ..adapters import from_docling
from .. import verify


def enrich(document: Any, **_: Any) -> dict[str, Any]:
    result = verify(from_docling(document))
    return {"invcheck": result.to_dict(), "invoice": result.normalized_invoice.to_dict() if result.normalized_invoice else None}


def register(*_: Any, **__: Any) -> dict[str, Any]:
    return {"name": "invcheck", "enrich": enrich}


register_plugin = register
