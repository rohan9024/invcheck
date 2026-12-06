"""FastAPI gate loaded only when the optional fastapi extra is installed."""

from __future__ import annotations

from typing import Any


def verify_invoice_dependency(invoice: Any = None, **options: Any) -> Any:
    try:
        from fastapi import Depends, HTTPException  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError("FastAPI is not installed. Install invcheck[fastapi].") from exc

    def validate(payload: Any) -> Any:
        from invcheck import verify
        result = verify(payload, **options)
        if not result.is_valid:
            raise HTTPException(status_code=422, detail={"type": "https://invcheck.dev/problems/invalid-invoice", "title": "Invoice failed invcheck", "status": 422, "detail": result.to_llm_feedback(), "errors": result.to_dict()["issues"]})
        return result

    if invoice is None:
        return Depends(validate)
    return validate(invoice)


__all__ = ["verify_invoice_dependency"]
