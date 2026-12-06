"""Pydantic v2 validators loaded only when callers import this module."""
from __future__ import annotations
from typing import Any, Callable
from invcheck import verify


class InvCheckInvoice:
    def invcheck_verify(self, **options: Any):
        payload = self.model_dump() if hasattr(self, "model_dump") else self.__dict__
        return verify(payload, **options)


class InvCheckValidator:
    def __init__(self, **options: Any): self.options = options
    def __call__(self, value: Any) -> Any:
        result = verify(value, **self.options)
        if not result.is_valid: raise ValueError(result.to_llm_feedback())
        return value


def invcheck_model(*, mode: str = "strict", pack: str | None = None, **options: Any):
    def decorator(model: Any) -> Any:
        try:
            from pydantic import model_validator  # type: ignore[import-not-found]
        except ImportError as exc:
            raise ImportError("Pydantic is not installed. Install invcheck[pydantic].") from exc
        validator = model_validator(mode="after")(lambda value: (InvCheckValidator(mode=mode, compliance=pack or "generic", **options)(value.model_dump()), value)[1])
        setattr(model, "__invcheck_validator__", validator)
        return model
    return decorator
