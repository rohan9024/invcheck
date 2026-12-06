from __future__ import annotations
from typing import Any
from invcheck import verify


class InvCheckCrewTool:
    name = "invcheck_verify"
    description = "Verify extracted financial documents."
    def run(self, invoice: Any) -> dict[str, Any]: return verify(invoice).to_dict()
