from __future__ import annotations
import json
from typing import Any
from invcheck import verify, match_documents


class InvCheckVerifyTool:
    name = "invcheck_verify"
    description = "Verify invoice arithmetic and compliance."
    def _run(self, invoice: Any) -> str: return json.dumps(verify(invoice).to_dict(), default=str)
    def invoke(self, invoice: Any) -> dict[str, Any]: return verify(invoice).to_dict()


class InvCheckMatchTool:
    name = "invcheck_match"
    description = "Match invoice, PO and GRN."
    def invoke(self, inputs: dict[str, Any]) -> dict[str, Any]: return match_documents(inputs["invoice"], inputs["purchase_order"], inputs.get("goods_receipt"))


def invcheck_node(state: dict[str, Any]) -> dict[str, Any]:
    payload = state.get("invoice", state.get("input", state))
    return {**state, "invcheck": verify(payload).to_dict()}


def runnable_verify(value: Any) -> dict[str, Any]: return verify(value).to_dict()
