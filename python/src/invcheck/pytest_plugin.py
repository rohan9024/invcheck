"""Optional pytest11 integration for deterministic invoice gates.

The module is never imported by :mod:`invcheck` itself.  Pytest imports it
only when the advertised entry point is discovered, so the core remains
stdlib-only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


def pytest_addoption(parser: Any) -> None:
    group = parser.getgroup("invcheck")
    group.addoption("--invcheck-pack", action="store", default=None, help="EN 16931 profile passed to invcheck verification")
    group.addoption("--invcheck-min-accuracy", action="store", type=float, default=None, help="Fail the invcheck evaluation gate below this accuracy")


@dataclass
class _EvalGate:
    config: Any
    observed: int = 0
    correct: int = 0

    def __call__(self, payload: Any, expected_valid: bool, *, pack: str | None = None, mode: str = "strict", **kwargs: Any) -> Any:
        from . import verify
        result = verify(payload, compliance=pack or self.config.getoption("--invcheck-pack") or "generic", mode=mode, **kwargs)
        self.observed += 1
        self.correct += int(result.is_valid is bool(expected_valid))
        return result

    @property
    def accuracy(self) -> float:
        return self.correct / self.observed if self.observed else 1.0


def pytest_configure(config: Any) -> None:
    gate = _EvalGate(config)
    config._invcheck_eval_gate = gate

    def finish() -> None:
        minimum = config.getoption("--invcheck-min-accuracy")
        if minimum is not None and gate.observed and gate.accuracy < minimum:
            raise AssertionError(f"invcheck evaluation accuracy {gate.accuracy:.4f} is below required {minimum:.4f} ({gate.correct}/{gate.observed})")

    config.add_cleanup(finish)


_pytest: Any = None
try:  # pragma: no cover - exercised by pytest's plugin loader
    import pytest as _pytest
except ImportError:  # pragma: no cover - core imports must work without pytest
    _pytest = None


if _pytest is not None:

    @_pytest.fixture
    def invcheck_assert_valid(request: Any) -> Callable[..., Any]:
        def assert_valid(payload: Any, *, pack: str | None = None, mode: str = "strict", **kwargs: Any) -> Any:
            from . import verify
            selected = pack or request.config.getoption("--invcheck-pack") or "generic"
            result = verify(payload, compliance=selected, mode=mode, **kwargs)
            if not result.is_valid:
                diagnostics = "\n".join(f"[{issue.severity.value}] {issue.rule_id} {issue.field}: {issue.message}" for issue in result.issues)
                raise AssertionError(f"invcheck invoice is invalid under {selected!r}.\n{diagnostics}\n\n{result.to_llm_feedback()}")
            return result

        return assert_valid

    @_pytest.fixture
    def invcheck_assert_match() -> Callable[..., Any]:
        def assert_match(invoice: Any, po: Any, grn: Any = None, *, allow_decisions: tuple[str, ...] = ("APPROVE",), **kwargs: Any) -> dict[str, Any]:
            from . import match_documents
            result = match_documents(invoice, po, grn, **kwargs)
            if result.get("decision") not in allow_decisions:
                raise AssertionError(f"invcheck match decision {result.get('decision')!r} not in {allow_decisions!r}: {result.get('reason_codes', [])}")
            return result

        return assert_match

    @_pytest.fixture
    def invcheck_eval_gate(request: Any) -> _EvalGate:
        return request.config._invcheck_eval_gate
