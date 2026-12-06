from __future__ import annotations
from typing import Any, Callable
from invcheck import verify


def pydantic_ai_validator(**options: Any) -> Callable[[Any], Any]:
    def validate(value: Any) -> Any:
        result = verify(value, **options)
        if result.is_valid: return value
        try:
            from pydantic_ai import ModelRetry  # type: ignore
            raise ModelRetry(result.to_llm_feedback())
        except ImportError:
            class ModelRetryFallback(ValueError): pass
            raise ModelRetryFallback(result.to_llm_feedback())
    return validate
