from __future__ import annotations
from typing import Any
from invcheck import verify


class InvCheckDocumentPostprocessor:
    def postprocess_nodes(self, nodes: list[Any], **_: Any) -> list[Any]:
        for node in nodes:
            payload = getattr(node, "metadata", node if isinstance(node, dict) else {})
            result = verify(payload)
            if isinstance(node, dict): node["invcheck"] = result.to_dict()
            else: setattr(node, "invcheck", result.to_dict())
        return nodes


class InvCheckToolSpec:
    def verify_invoice(self, invoice: Any) -> dict[str, Any]: return verify(invoice).to_dict()
