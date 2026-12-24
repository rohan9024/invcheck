"""Dependency-free invcheck CLI used by pip, uvx and CI actions."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import webbrowser
from importlib import resources
from xml.sax.saxutils import escape as xml_escape
from pathlib import Path
from typing import Any, Iterable

from invcheck import check_file, generate_html_report, generate_markdown_report, render_ascii_table, match_documents, verify
from invcheck.normalizer import normalize_invoice


def _json(value: Any) -> str:
    return json.dumps(value, default=str, indent=2)


def _sarif(results: Iterable[Any]) -> dict[str, Any]:
    rows = []
    for result in results:
        for issue in result.issues:
            rows.append({"ruleId": issue.rule_id, "level": "error" if issue.severity.value == "CRITICAL" else "warning", "message": {"text": issue.message}, "locations": [{"physicalLocation": {"artifactLocation": {"uri": "invoice"}}}]})
    return {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json", "runs": [{"tool": {"driver": {"name": "invcheck", "informationUri": "https://github.com/rohan9024/invcheck"}}, "results": rows}]}


def _files(target: str) -> list[Path]:
    path = Path(target)
    if path.is_file():
        return [path]
    if any(char in target for char in "*?[]"):
        return sorted(Path.cwd().glob(target))
    return sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in {".json", ".xml", ".pdf", ".csv", ".xlsx"})


def _verify_command(args: argparse.Namespace) -> int:
    results = []
    is_scan = getattr(args, "command", None) == "scan"
    for path in _files(args.path):
        result = check_file(path, pack=args.pack, mode=args.mode, tolerance=args.tolerance)
        results.append(result)
        invoice = result.normalized_invoice or normalize_invoice(path)
        if args.format == "json" and not is_scan:
            print(_json(result.to_dict()))
        elif args.format in {"sarif", "junit", "csv"}:
            continue
        elif args.format == "md":
            print(generate_markdown_report(result, invoice))
        elif args.format == "html":
            print(generate_html_report(result, invoice))
        elif args.format == "table":
            print(render_ascii_table(result, invoice))
        elif args.format == "github":
            for issue in result.issues:
                print(f"::{'error' if issue.severity.value == 'CRITICAL' else 'warning'} title={issue.rule_id}::{issue.message}")
        else:
            print(f"{path}: {'VALID' if result.is_valid else 'INVALID'} ({result.triage})")
            for issue in result.issues:
                print(f"  [{issue.severity.value}] {issue.rule_id}: {issue.message}")
    if args.format == "json" and is_scan:
        print(_json([result.to_dict() for result in results]))
    elif args.format == "sarif":
        print(_json(_sarif(results)))
    elif args.format == "junit":
        failures = sum(1 for result in results if not result.is_valid)
        cases = []
        for index, result in enumerate(results):
            body = "" if result.is_valid else f"<failure message=\"{xml_escape(result.to_llm_feedback())}\" />"
            cases.append(f"<testcase classname=\"invcheck\" name=\"document-{index}\">{body}</testcase>")
        print(f"<testsuite name=\"invcheck\" tests=\"{len(results)}\" failures=\"{failures}\">{''.join(cases)}</testsuite>")
    elif args.format == "csv":
        writer = csv.writer(sys.stdout)
        writer.writerow(["document", "valid", "triage", "rule_id", "severity", "field", "message"])
        for index, result in enumerate(results):
            if not result.issues:
                writer.writerow([index, result.is_valid, result.triage, "", "", "", ""])
            for issue in result.issues:
                writer.writerow([index, result.is_valid, result.triage, issue.rule_id, issue.severity.value, issue.field, issue.message])
    return 1 if any((not r.is_valid) or (args.fail_on == "warning" and r.warnings) for r in results) else 0


def _bench_command(args: argparse.Namespace) -> int:
    if not args.path:
        from invcheck.benchmark import run_builtin_benchmark
        report = run_builtin_benchmark()
        print(_json(report) if args.format == "json" else "# invcheck bench\n\n" + "\n".join(f"- {key}: {value}" for key, value in report.items()))
        return 0
    root = Path(args.path)
    paths = sorted(root.glob("*.json"))
    if not paths:
        print(_json({"cases": 0, "error": "No fixture cases found"})); return 2
    correct = 0; true_positive = 0; true_negative = 0; false_positive = 0; false_negative = 0
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        observed = verify(payload).is_valid; expected = bool(payload.get("expected", {}).get("is_valid")); correct += int(observed == expected)
        if observed and expected: true_positive += 1
        elif not observed and not expected: true_negative += 1
        elif observed: false_positive += 1
        else: false_negative += 1
    accuracy = correct / len(paths)
    report = {"cases": len(paths), "correct": correct, "true_positive": true_positive, "true_negative": true_negative, "false_positive": false_positive, "false_negative": false_negative, "accuracy": accuracy, "precision": true_positive / max(1, true_positive + false_positive), "recall": true_positive / max(1, true_positive + false_negative), "false_positive_rate": false_positive / max(1, false_positive + true_negative), "benchmark": "observed fixture measurements; not a model accuracy claim"}
    print(_json(report) if args.format == "json" else "# invcheck bench\n\n" + "\n".join(f"- {key}: {value}" for key, value in report.items()))
    return 0


def _skill_text(name: str) -> str:
    return resources.files("invcheck.skills.invcheck").joinpath(name).read_text(encoding="utf-8")


def _skill_command(args: argparse.Namespace) -> int:
    if args.skill_action == "show":
        print(_skill_text("SKILL.md")); return 0
    target = args.target
    mapping = {"claude": [".claude/skills"], "cursor": [".cursor/skills"], "codex": [".agents/skills"], "copilot": [".agents/skills"], "agents": [".agents/skills"]}
    if target == "auto":
        target = "claude" if (args.dir / ".claude").exists() else "cursor" if (args.dir / ".cursor").exists() else "agents"
    targets = list(mapping) if target == "all" else [target]
    for selected in targets:
        for root in mapping[selected]:
            destination = args.dir / root / "invcheck"; destination.mkdir(parents=True, exist_ok=True)
            (destination / "SKILL.md").write_text(_skill_text("SKILL.md"), encoding="utf-8")
            (destination / "api-cheatsheet.md").write_text(_skill_text("references/api-cheatsheet.md"), encoding="utf-8")
            print(destination)
    return 0


def _convert_command(args: argparse.Namespace) -> int:
    source = Path(args.input); raw = source.read_text(encoding="utf-8-sig")
    from invcheck.export_xml import to_cii_xml, to_ubl_xml
    if args.to == "json":
        report = check_file(source, pack={"xrechnung": "eu-de", "peppol": "eu-peppol"}.get(args.profile, args.profile if args.profile == "en16931" else None))
        output = _json(report.normalized_invoice.to_dict() if report.normalized_invoice else report.to_dict())
    else:
        invoice = json.loads(raw) if source.suffix.lower() == ".json" else raw
        output = to_ubl_xml(invoice, profile=("en16931" if args.profile == "factur-x" else args.profile), validate=not args.no_validate) if args.to == "ubl" else to_cii_xml(invoice, profile=args.profile, validate=not args.no_validate)
    if args.out:
        Path(args.out).write_text(output, encoding="utf-8"); print(args.out)
    else: print(output)
    return 0


def _view_command(args: argparse.Namespace) -> int:
    from invcheck.html_report import render_html
    report = check_file(Path(args.path)); output = render_html(report, title=args.title, privacy_mode=args.privacy_mode, redact=args.redact)
    destination = Path(args.out) if args.out else Path(args.path).with_suffix(".html")
    destination.write_text(output, encoding="utf-8")
    if args.open: webbrowser.open(destination.resolve().as_uri())
    print(destination)
    return 0


def _fuzz_command(args: argparse.Namespace) -> int:
    from invcheck.fuzz import generate_fuzz_suite
    payload = json.loads(Path(args.path).read_text(encoding="utf-8")); output_dir = Path(args.out_dir); output_dir.mkdir(parents=True, exist_ok=True)
    cases = generate_fuzz_suite(payload, count=args.count, seed=args.seed)
    for case in cases: (output_dir / f"case_{case['case']:04d}.json").write_text(_json(case), encoding="utf-8")
    print(_json({"count": len(cases), "out_dir": str(output_dir)})); return 0


def _score_command(args: argparse.Namespace) -> int:
    from invcheck.badge import to_badge_svg

    target = Path(args.path)
    if target.suffix.lower() == ".jsonl":
        reports = [verify(json.loads(line)) for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        reports = [check_file(path, pack=args.pack) for path in _files(args.path)]
    scores = [report.invcheck_score for report in reports]
    money: dict[str, str] = {}
    for report in reports:
        for currency, amount in report.money_at_risk.items():
            money[currency] = str(float(money.get(currency, "0")) + float(amount))
    summary = {"cases": len(reports), "average_invcheck_score": sum(scores) / max(1, len(scores)), "money_at_risk": money, "worst_fields": [issue.field for report in reports for issue in report.issues][:10], "verdicts": {verdict: sum(1 for report in reports if report.verdict == verdict) for verdict in ("PASS", "FAIL", "INDETERMINATE")}}
    if args.format == "svg":
        print(to_badge_svg(reports[0] if reports else {"verdict": "INDETERMINATE"})); return 0
    if args.format == "sarif":
        print(_json(_sarif(reports))); return 0
    if args.format == "junit":
        failures = sum(1 for report in reports if report.verdict != "PASS")
        cases = []
        for index, report in enumerate(reports):
            body = "" if report.verdict == "PASS" else f'<failure message="{xml_escape(report.to_llm_feedback())}" />'
            cases.append(f'<testcase classname="invcheck" name="document-{index}">{body}</testcase>')
        print(f'<testsuite name="invcheck-score" tests="{len(reports)}" failures="{failures}">{"".join(cases)}</testsuite>')
        return 0 if failures == 0 else 1
    if args.format in {"markdown", "md"}:
        print("# invcheck score\n\n" + "\n".join(f"- **{key}:** `{value}`" for key, value in summary.items())); return 0
    print(_json(summary) if args.format == "json" else " | ".join(f"{key}={value}" for key, value in summary.items()))
    return 0 if all(report.verdict == "PASS" for report in reports) else 1


def _mock_command(args: argparse.Namespace) -> int:
    from invcheck.mock import generate_mock_invoices

    output = Path(args.out)
    output.mkdir(parents=True, exist_ok=True)
    for invoice in generate_mock_invoices(country=args.country, count=args.count, corrupt_ratio=args.corrupt_ratio, seed=args.seed):
        destination = output / f"{invoice['invoice_number']}.json"
        destination.write_text(_json(invoice), encoding="utf-8")
    print(_json({"count": args.count, "out": str(output)})); return 0


def _eval_command(args: argparse.Namespace) -> int:
    from invcheck.evaluate import evaluate_dataset

    print(_json(evaluate_dataset(args.dataset, baseline=args.baseline, candidate=args.candidate))); return 0


def _learn_command(args: argparse.Namespace) -> int:
    from invcheck.evaluate import generate_regression_test

    original = json.loads(Path(args.original).read_text(encoding="utf-8"))
    corrected = json.loads(Path(args.corrected).read_text(encoding="utf-8"))
    print(generate_regression_test(original, corrected, output=args.out)); return 0


def _policy_command(args: argparse.Namespace) -> int:
    from invcheck.policy import check_policy

    invoice = json.loads(Path(args.invoice).read_text(encoding="utf-8"))
    print(_json(check_policy(invoice, args.policy, dry_run=args.dry_run)))
    return 1 if not check_policy(invoice, args.policy, dry_run=args.dry_run)["passed"] and not args.dry_run else 0


def _audit_command(args: argparse.Namespace) -> int:
    from invcheck.audit import create_audit_bundle, verify_audit_bundle

    if args.audit_action == "export":
        source = json.loads(Path(args.input).read_text(encoding="utf-8"))
        print(_json(create_audit_bundle(source, args.out, privacy_mode=args.privacy_mode)))
    else:
        print(_json(verify_audit_bundle(args.input)))
    return 0


def _diff_command(args: argparse.Namespace) -> int:
    left = normalize_invoice(json.loads(Path(args.left).read_text(encoding="utf-8"))).to_dict()
    right = normalize_invoice(json.loads(Path(args.right).read_text(encoding="utf-8"))).to_dict()
    fields = sorted(set(left) | set(right))
    print(_json({"changes": [{"field": field, "left": left.get(field), "right": right.get(field)} for field in fields if left.get(field) != right.get(field)]}))
    return 0


def _badge_command(args: argparse.Namespace) -> int:
    from invcheck.badge import to_badge_svg

    report = json.loads(Path(args.input).read_text(encoding="utf-8"))
    Path(args.out).write_text(to_badge_svg(report, privacy_mode=args.privacy_mode), encoding="utf-8")
    print(args.out); return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="invcheck", description="Deterministic financial integrity and e-invoice pre-flight verifier")
    sub = parser.add_subparsers(dest="command")
    verify_parser = sub.add_parser("verify", help="verify one invoice")
    verify_parser.add_argument("path"); verify_parser.add_argument("--pack", "--compliance", dest="pack", default=None); verify_parser.add_argument("--mode", choices=["strict", "normalize", "repair"], default="strict"); verify_parser.add_argument("--explain", action="store_true"); verify_parser.add_argument("--format", choices=["json", "sarif", "table", "md", "html", "github"], default="json"); verify_parser.add_argument("--fail-on", choices=["error", "warning"], default="error"); verify_parser.add_argument("--tolerance", type=float, default=0.02)
    scan_parser = sub.add_parser("scan", help="recursively verify a directory or glob")
    scan_parser.add_argument("path"); scan_parser.add_argument("--pack", default=None); scan_parser.add_argument("--mode", choices=["strict", "normalize", "repair"], default="strict"); scan_parser.add_argument("--format", choices=["json", "sarif", "junit", "csv", "table", "md", "html", "github"], default="json"); scan_parser.add_argument("--fail-on", choices=["error", "warning"], default="error"); scan_parser.add_argument("--tolerance", type=float, default=0.02)
    match_parser = sub.add_parser("match", help="match invoice, PO and optional GRN"); match_parser.add_argument("invoice"); match_parser.add_argument("purchase_order"); match_parser.add_argument("goods_receipt", nargs="?")
    hybrid_parser = sub.add_parser("hybrid", help="audit embedded e-invoice XML against visual JSON"); hybrid_parser.add_argument("pdf"); hybrid_parser.add_argument("visual", nargs="?")
    bench_parser = sub.add_parser("bench", help="measure the built-in fixture corpus"); bench_parser.add_argument("path", nargs="?"); bench_parser.add_argument("--format", choices=["json", "md"], default="json")
    eval_parser = sub.add_parser("eval", help="evaluate an extraction dataset"); eval_parser.add_argument("eval_action", choices=["run", "compare"], nargs="?", default="run"); eval_parser.add_argument("dataset"); eval_parser.add_argument("--baseline"); eval_parser.add_argument("--candidate")
    score = sub.add_parser("score", help="summarize scores and money at risk"); score.add_argument("path"); score.add_argument("--pack"); score.add_argument("--format", choices=["table", "json", "markdown", "md", "sarif", "junit", "svg"], default="table")
    mock = sub.add_parser("mock", help="generate GDPR-safe deterministic invoices"); mock.add_argument("--country", default="DE"); mock.add_argument("--count", type=int, default=1); mock.add_argument("--corrupt-ratio", type=float, default=0.0); mock.add_argument("--seed", type=int, default=42); mock.add_argument("--out", default="mock_invoices")
    learn_parser = sub.add_parser("learn", help="turn a correction into a regression test"); learn_parser.add_argument("original"); learn_parser.add_argument("corrected"); learn_parser.add_argument("-o", "--out", required=True)
    policy_parser = sub.add_parser("policy", help="evaluate a policy-as-code file"); policy_parser.add_argument("policy_action", choices=["check"]); policy_parser.add_argument("invoice"); policy_parser.add_argument("--policy", required=True); policy_parser.add_argument("--dry-run", action="store_true")
    audit_parser = sub.add_parser("audit", help="create or verify portable audit bundles"); audit_parser.add_argument("audit_action", choices=["export", "verify"]); audit_parser.add_argument("input"); audit_parser.add_argument("--out", default="invoice-audit-bundle"); audit_parser.add_argument("--privacy-mode", action="store_true")
    badge_parser = sub.add_parser("badge", help="write a cryptographic SVG badge"); badge_parser.add_argument("input"); badge_parser.add_argument("--out", default="invcheck-badge.svg"); badge_parser.add_argument("--privacy-mode", action="store_true")
    diff_parser = sub.add_parser("diff", help="compare two normalized invoices"); diff_parser.add_argument("left"); diff_parser.add_argument("right")
    sub.add_parser("mcp", help="start the stdio MCP server")
    skill_parser = sub.add_parser("skill", help="show or install the bundled Agent Skill")
    skill_actions = skill_parser.add_subparsers(dest="skill_action", required=True)
    skill_actions.add_parser("show", help="print SKILL.md")
    install = skill_actions.add_parser("install", help="install the skill into an agent directory")
    install.add_argument("--target", choices=["auto", "claude", "cursor", "codex", "copilot", "agents", "all"], default="auto")
    install.add_argument("--dir", type=Path, default=Path("."))
    convert = sub.add_parser("convert", help="convert JSON/XML into UBL or CII")
    convert.add_argument("input"); convert.add_argument("--to", choices=["ubl", "cii", "json"], required=True); convert.add_argument("--profile", choices=["en16931", "xrechnung", "peppol", "factur-x"], default="en16931"); convert.add_argument("-o", "--out"); convert.add_argument("--no-validate", action="store_true")
    view = sub.add_parser("view", help="write an XSS-safe HTML report")
    view.add_argument("path"); view.add_argument("-o", "--out"); view.add_argument("--title"); view.add_argument("--open", action="store_true"); view.add_argument("--privacy-mode", action="store_true"); view.add_argument("--redact", action="store_true")
    fuzz = sub.add_parser("fuzz", help="generate deterministic corrupted invoices")
    fuzz.add_argument("path"); fuzz.add_argument("--count", type=int, default=25); fuzz.add_argument("--seed", type=int, default=42); fuzz.add_argument("--out-dir", default="fuzz_out")
    serve = sub.add_parser("serve", help="start the zero-dependency HTTP API")
    serve.add_argument("--host", default="127.0.0.1"); serve.add_argument("--port", type=int, default=8000); serve.add_argument("--max-bytes", type=int, default=5 * 1024 * 1024)
    sub.add_parser("doctor", help="show runtime diagnostics")
    parser.add_argument("legacy_path", nargs="?"); parser.add_argument("--tolerance", type=float, default=0.02); parser.add_argument("--heal", action="store_true"); parser.add_argument("--format", choices=["text", "json", "md", "html", "sarif", "github"], default="text"); parser.add_argument("--fail-on", choices=["error", "warning"], default="error"); parser.add_argument("--compliance", default="generic"); parser.add_argument("--mcp", action="store_true")
    return parser


def main() -> None:
    parser = _parser(); args = parser.parse_args()
    if args.command == "mcp" or args.mcp:
        from invcheck.mcp import serve_stdio
        serve_stdio(); return
    if args.command in {"verify", "scan"}:
        raise SystemExit(_verify_command(args))
    if args.command == "bench":
        raise SystemExit(_bench_command(args))
    if args.command == "eval": raise SystemExit(_eval_command(args))
    if args.command == "score": raise SystemExit(_score_command(args))
    if args.command == "mock": raise SystemExit(_mock_command(args))
    if args.command == "learn": raise SystemExit(_learn_command(args))
    if args.command == "policy": raise SystemExit(_policy_command(args))
    if args.command == "audit": raise SystemExit(_audit_command(args))
    if args.command == "badge": raise SystemExit(_badge_command(args))
    if args.command == "diff": raise SystemExit(_diff_command(args))
    if args.command == "skill": raise SystemExit(_skill_command(args))
    if args.command == "convert": raise SystemExit(_convert_command(args))
    if args.command == "view": raise SystemExit(_view_command(args))
    if args.command == "fuzz": raise SystemExit(_fuzz_command(args))
    if args.command == "serve":
        from invcheck.server import serve
        serve(args.host, args.port, args.max_bytes); return
    if args.command == "doctor":
        from invcheck.doctor import doctor
        print(_json(doctor())); return
    if args.command == "match":
        inv = json.loads(Path(args.invoice).read_text(encoding="utf-8")); po = json.loads(Path(args.purchase_order).read_text(encoding="utf-8")); grn = json.loads(Path(args.goods_receipt).read_text(encoding="utf-8")) if args.goods_receipt else None
        print(_json(match_documents(inv, po, grn))); return
    if args.command == "hybrid":
        from invcheck.hybrid import verify_hybrid_pdf
        visual = json.loads(Path(args.visual).read_text(encoding="utf-8")) if args.visual else None
        print(_json(verify_hybrid_pdf(Path(args.pdf), visual_invoice=visual))); return
    if not args.legacy_path:
        parser.print_help(); return
    legacy = argparse.Namespace(path=args.legacy_path, pack=args.compliance, mode="repair" if args.heal else "strict", format="json" if args.format == "json" else ("md" if args.format == "md" else "html" if args.format == "html" else "table"), fail_on=args.fail_on, tolerance=args.tolerance)
    raise SystemExit(_verify_command(legacy))


if __name__ == "__main__":
    main()
