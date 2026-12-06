"""Lazy, optional framework integrations for invcheck."""

import json
from typing import Any, Dict


def get_openai_tool_schema() -> Dict[str, Any]:
    return {"type": "function", "function": {"name": "verify_invoice", "description": "Verify extracted invoice arithmetic, identifiers, and compliance.", "parameters": {"type": "object", "properties": {"invoice_data": {"type": "object"}, "heal": {"type": "boolean", "default": False}}, "required": ["invoice_data"]}}}


def as_langchain_tool() -> Any:
    try:
        from langchain.tools import tool  # type: ignore
    except ImportError as exc:
        raise ImportError("LangChain is not installed. Install invcheck[ai].") from exc
    from invcheck import verify
    @tool("verify_invoice")
    def langchain_verify_invoice(invoice_payload: str) -> str:
        try: payload = json.loads(invoice_payload)
        except Exception: payload = invoice_payload
        return json.dumps(verify(payload).to_dict(), default=str)
    return langchain_verify_invoice
