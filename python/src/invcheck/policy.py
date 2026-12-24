"""Safe, dependency-free policy-as-code evaluator.

Conditions are parsed with :mod:`ast` and only a small expression subset is
accepted.  No policy text is ever passed to ``eval`` or ``exec``.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any, Mapping


STARTER_POLICIES: dict[str, dict[str, Any]] = {
    "strict_eu_accounts_payable": {"name": "strict_eu_accounts_payable", "version": "1.0", "rules": [{"id": "eu-total-required", "condition": "grand_total is None", "severity": "critical", "action": "block", "message": "A payable invoice must declare a total."}]},
    "india_gst_ap": {"name": "india_gst_ap", "version": "1.0", "rules": [{"id": "gst-total-required", "condition": "grand_total is None", "severity": "critical", "action": "block"}]},
    "us_vendor_ap": {"name": "us_vendor_ap", "version": "1.0", "rules": [{"id": "us-total-required", "condition": "grand_total is None", "severity": "critical", "action": "block"}]},
}


def _scalar(value: str) -> Any:
    value = value.strip()
    if value.lower() in {"true", "false"}:
        return value.lower() == "true"
    if value.lower() in {"null", "none"}:
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value.strip("'\"")


def _subset_yaml(text: str) -> dict[str, Any]:
    """Parse the small mapping/list subset used by starter policies."""
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass
    result: dict[str, Any] = {}
    current_list: list[dict[str, Any]] | None = None
    current_item: dict[str, Any] | None = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        if stripped.startswith("-"):
            if current_list is None:
                continue
            item_text = stripped[1:].strip()
            current_item = {}
            if ":" in item_text:
                key, value = item_text.split(":", 1)
                current_item[key.strip()] = _scalar(value)
            else:
                current_item["value"] = _scalar(item_text)
            current_list.append(current_item)
            continue
        if ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        key, value = key.strip(), value.strip()
        indent = len(line) - len(line.lstrip())
        if current_list is not None and current_item is not None and indent > 0:
            current_item[key] = _scalar(value)
            continue
        if not value:
            current_list = []
            result[key] = current_list
            current_item = None
        else:
            result[key] = _scalar(value)
            current_list = None
            current_item = None
    return result


def load_policy(policy: Mapping[str, Any] | str | Path) -> dict[str, Any]:
    if isinstance(policy, Mapping):
        parsed = dict(policy)
        return _inherit_policy(parsed)
    if isinstance(policy, str) and policy in STARTER_POLICIES:
        return _inherit_policy(dict(STARTER_POLICIES[policy]))
    is_file = False
    if isinstance(policy, Path):
        is_file = policy.is_file()
    elif isinstance(policy, str):
        try:
            is_file = Path(policy).is_file()
        except (OSError, ValueError):
            is_file = False
    text = Path(policy).read_text(encoding="utf-8") if is_file else str(policy)
    return _inherit_policy(_subset_yaml(text))


def _inherit_policy(policy: dict[str, Any]) -> dict[str, Any]:
    parent_name = policy.get("extends")
    if not parent_name:
        return policy
    parent = STARTER_POLICIES.get(str(parent_name))
    if not parent:
        return policy
    merged = dict(parent)
    merged.update(policy)
    merged["rules"] = list(parent.get("rules", [])) + list(policy.get("rules", []))
    return merged


def _lookup(context: Mapping[str, Any], name: str) -> Any:
    value: Any = context
    for part in name.split("."):
        if isinstance(value, Mapping):
            value = value.get(part)
        else:
            value = getattr(value, part, None)
    return value


def _safe_condition(expression: str, context: Mapping[str, Any]) -> bool:
    tree = ast.parse(expression, mode="eval")

    def visit(node: ast.AST) -> Any:
        if isinstance(node, ast.Expression): return visit(node.body)
        if isinstance(node, ast.Constant): return node.value
        if isinstance(node, ast.Name): return _lookup(context, node.id)
        if isinstance(node, ast.Attribute): return _lookup(context, ast.unparse(node))
        if isinstance(node, ast.Subscript): return visit(node.value)[visit(node.slice)]
        if isinstance(node, ast.List): return [visit(item) for item in node.elts]
        if isinstance(node, ast.Tuple): return tuple(visit(item) for item in node.elts)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.Not, ast.USub, ast.UAdd)):
            value = visit(node.operand)
            return not value if isinstance(node.op, ast.Not) else (-value if isinstance(node.op, ast.USub) else +value)
        if isinstance(node, ast.BoolOp):
            values = [bool(visit(item)) for item in node.values]
            return all(values) if isinstance(node.op, ast.And) else any(values)
        if isinstance(node, ast.Compare):
            left = visit(node.left)
            for operation, comparator in zip(node.ops, node.comparators):
                right = visit(comparator)
                if isinstance(operation, ast.Eq): ok = left == right
                elif isinstance(operation, ast.NotEq): ok = left != right
                elif isinstance(operation, ast.Gt): ok = left > right
                elif isinstance(operation, ast.GtE): ok = left >= right
                elif isinstance(operation, ast.Lt): ok = left < right
                elif isinstance(operation, ast.LtE): ok = left <= right
                elif isinstance(operation, ast.In): ok = left in right
                elif isinstance(operation, ast.NotIn): ok = left not in right
                elif isinstance(operation, ast.Is): ok = left is right
                elif isinstance(operation, ast.IsNot): ok = left is not right
                else: raise ValueError("unsupported policy comparison")
                if not ok: return False
                left = right
            return True
        raise ValueError(f"unsupported policy expression node: {type(node).__name__}")

    return bool(visit(tree))


def check_policy(invoice: Any, policy: Mapping[str, Any] | str | Path, *, dry_run: bool = False) -> dict[str, Any]:
    from .normalizer import normalize_invoice

    document = normalize_invoice(invoice).to_dict() if not isinstance(invoice, Mapping) else dict(invoice)
    selected_policy = load_policy(policy)
    rules = list(selected_policy.get("rules", [])) if isinstance(selected_policy.get("rules", []), list) else []
    country = str(document.get("country") or document.get("jurisdiction") or "").upper()
    overrides = selected_policy.get("country_overrides", {})
    if country and isinstance(overrides, Mapping) and isinstance(overrides.get(country), Mapping):
        override_rules = overrides[country].get("rules", [])
        if isinstance(override_rules, list):
            rules.extend(override_rules)
    findings: list[dict[str, Any]] = []
    actions: list[str] = []
    for rule in rules if isinstance(rules, list) else []:
        if not isinstance(rule, Mapping):
            continue
        condition = str(rule.get("condition", "False"))
        try:
            matched = _safe_condition(condition, document)
        except (SyntaxError, ValueError, TypeError, KeyError):
            findings.append({"id": rule.get("id", "POLICY_INVALID"), "severity": "critical", "message": "Policy condition is invalid or uses a forbidden expression.", "condition": condition})
            continue
        if matched:
            action = str(rule.get("action") or (rule.get("actions") or ["review"])[0])
            actions.append(action)
            findings.append({"id": rule.get("id", "POLICY_RULE"), "severity": str(rule.get("severity", "warning")), "action": action, "message": str(rule.get("message", "Policy rule matched.")), "condition": condition})
    blocked = any(item.get("action") == "block" or item.get("severity") == "critical" for item in findings)
    return {"passed": not findings, "blocked": blocked, "dry_run": dry_run, "policy_name": selected_policy.get("name", "unnamed"), "policy_version": selected_policy.get("version", "1"), "findings": findings, "actions": actions}


__all__ = ["STARTER_POLICIES", "load_policy", "check_policy"]
