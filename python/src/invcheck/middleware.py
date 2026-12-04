"""Framework-light retry middleware. Optional frameworks are never core dependencies."""
from functools import wraps
from typing import Any, Callable
def to_llm_feedback(result: Any) -> str:
    return result.to_reflection_prompt()

def validate_extraction(payload: Any, *, profile: str = "invoice", tolerance: float = 0.02):
    from . import verify
    result = verify(payload, tolerance=tolerance)
    return result, to_llm_feedback(result)

def pydantic_validator(*, profile: str = "invoice", tolerance: float = 0.02):
    """Decorator usable as a PydanticAI/Instructor result validator."""
    def decorator(fn: Callable[..., Any]):
        @wraps(fn)
        def wrapped(*args: Any, **kwargs: Any):
            from . import verify
            value = fn(*args, **kwargs)
            result = verify(value, tolerance=tolerance)
            if not result.is_valid:
                raise ValueError(result.to_reflection_prompt())
            return value
        return wrapped
    return decorator
