from __future__ import annotations
from typing import Any, Callable
from invcheck import verify


def instructor_validator(**options: Any) -> Callable[[Any], Any]:
    def validate(value: Any) -> Any:
        result = verify(value, **options)
        if not result.is_valid: raise ValueError(result.to_llm_feedback())
        return value
    return validate


def patch_retry_hook(value: Any, **options: Any) -> dict[str, Any]:
    result = verify(value, **options)
    return {"ok": result.is_valid, "feedback": result.to_llm_feedback(), "patches": result.patches}
