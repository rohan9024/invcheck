"""Framework-neutral deterministic extraction retry loop."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable



@dataclass
class HealingAttempt:
    attempt: int
    payload: Any
    result: Any

    def to_dict(self) -> dict[str, Any]:
        return {"attempt": self.attempt, "payload": self.payload, "result": self.result.to_dict()}


@dataclass
class HealingResult:
    invoice: Any
    result: Any
    attempts: list[HealingAttempt] = field(default_factory=list)
    patches: list[dict[str, Any]] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return bool(self.result.is_valid)

    @property
    def final_invoice(self) -> Any:
        return self.invoice

    def to_llm_feedback(self) -> str:
        return self.result.to_llm_feedback()

    def to_dict(self) -> dict[str, Any]:
        return {"is_valid": self.is_valid, "invoice": getattr(self.invoice, "to_dict", lambda: self.invoice)(), "result": self.result.to_dict(), "attempts": [a.to_dict() for a in self.attempts], "patches": self.patches}


def verify_with_healing(
    extract_fn: Callable[[str], Any] | Callable[[], Any],
    *,
    max_attempts: int = 2,
    mode: str = "strict",
    repair_rounding_within: float | None = None,
    source: str = "",
    **verify_options: Any,
) -> HealingResult:
    """Call an extractor, verify it, and retry with deterministic feedback.

    The callback may accept the feedback string or no arguments. No framework
    package is imported, and the callback is never called after success.
    """
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1")
    attempts: list[HealingAttempt] = []
    feedback = ""
    payload: Any = None
    result: Any = None
    for number in range(1, max_attempts + 1):
        try:
            payload = extract_fn(feedback)  # type: ignore[call-arg]
        except TypeError:
            payload = extract_fn()  # type: ignore[call-arg]
        from . import verify
        result = verify(payload, mode=mode, **verify_options)
        attempts.append(HealingAttempt(number, payload, result))
        if result.is_valid:
            break
        feedback = result.to_llm_feedback()
    assert result is not None
    return HealingResult(payload, result, attempts, result.patches)
