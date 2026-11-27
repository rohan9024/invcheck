"""Agentic AI integrations, OpenAI Tools, and LangChain wrappers."""

import json
from typing import Any, Callable, Dict
from invcheck.types import VerificationResult


def get_openai_tool_schema() -> Dict[str, Any]:
    """JSON Schema for OpenAI Function Calling & Assistants API."""
    return {
        "type": "function",
        "function": {
            "name": "verify_invoice",
            "description": "Verifies mathematical integrity, tax calculations, and e-invoicing compliance of extracted invoice data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "invoice_data": {
                        "type": "object",
                        "description": "The extracted invoice data containing line items, subtotal, taxes, grand_total, and dates."
                    },
                    "heal": {
                        "type": "boolean",
                        "description": "Whether to auto-correct minor rounding errors and infer missing fields.",
                        "default": True
                    }
                },
                "required": ["invoice_data"]
            }
        }
    }


def as_langchain_tool() -> Any:
    """Convert invcheck into a native LangChain tool."""
    try:
        from langchain.tools import tool  # type: ignore
    except ImportError:
        raise ImportError("LangChain is not installed. Install with `pip install langchain`.")

    from invcheck import verify

    @tool("verify_invoice")
    def langchain_verify_invoice(invoice_payload: str) -> str:
        """Verifies invoice numbers, calculations, VAT/IBAN, and compliance. Returns verification summary and fixes."""
        try:
            data = json.loads(invoice_payload)
        except Exception:
            data = invoice_payload
        result = verify(data, heal=True)
        return json.dumps(result.to_dict(), indent=2)

    return langchain_verify_invoice