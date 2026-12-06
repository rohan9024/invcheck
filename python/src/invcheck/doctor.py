"""Runtime diagnostics without importing optional dependencies eagerly."""

from __future__ import annotations

import importlib.util
from importlib import resources
from typing import Any

from . import __version__


def doctor() -> dict[str, Any]:
    optional = ["pydantic", "pydantic_ai", "instructor", "langchain_core", "docling_core", "markitdown", "duckdb", "polars", "pandas", "fastapi"]
    try: skill = resources.files("invcheck.skills.invcheck").joinpath("SKILL.md").is_file()
    except (ModuleNotFoundError, FileNotFoundError): skill = False
    return {"version": __version__, "zero_dependency_core": True, "optional_extras": {name: importlib.util.find_spec(name) is not None for name in optional}, "pytest_plugin": importlib.util.find_spec("invcheck.pytest_plugin") is not None, "markitdown_plugin": True, "bundled_skill": skill, "bundled_benchmark": True}


__all__ = ["doctor"]
