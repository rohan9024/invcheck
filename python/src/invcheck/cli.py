"""Zero-dependency CLI with Rich fallback for terminal audits and CI/CD runs."""

import argparse
import json
import sys
from pathlib import Path

from invcheck import generate_html_report, generate_markdown_report, render_ascii_table, verify
from invcheck.repair import repair_invoice
from invcheck.normalizer import normalize_invoice


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="invcheck",
        description="High-precision invoice verification and schema auditor for IDP pipelines."
    )
    parser.add_argument("path", nargs="?", help="Path to invoice JSON, XML, or folder of invoices")
    parser.add_argument("--tolerance", type=float, default=0.02, help="Penny drift tolerance (default: 0.02)")
    parser.add_argument("--heal", action="store_true", help="Auto-repair minor math and field drift")
    parser.add_argument("--report", type=str, default=None, help="Output report file (.html or .md)")
    parser.add_argument("--repair", choices=["none", "suggest", "apply"], default="none", help="Emit safe JSON patches; apply only with explicit apply mode")
    parser.add_argument("--mcp", action="store_true", help="Run the MCP stdio server")
    parser.add_argument("--profile", default="invoice", choices=["invoice", "receipt", "purchase_order", "credit_note", "expense_report", "goods_receipt"])
    parser.add_argument("--compliance", default="generic")
    parser.add_argument("--rounding", choices=["half_up", "half_even"], default="half_up")
    parser.add_argument("--format", choices=["text", "json", "md", "html", "sarif", "github"], default="text")
    parser.add_argument("--fail-on", choices=["error", "warning"], default="error")

    args = parser.parse_args()
    if args.mcp:
        from invcheck.mcp import serve_stdio
        serve_stdio()
        return
    if not args.path:
        parser.error("path is required unless --mcp is used")
    target_path = Path(args.path)

    if not target_path.exists():
        print(f"Error: Path '{args.path}' does not exist.", file=sys.stderr)
        sys.exit(2)

    files = [target_path] if target_path.is_file() else list(target_path.glob("**/*.json")) + list(target_path.glob("**/*.xml"))
    if not files:
        print(f"No JSON or XML invoice files found in '{args.path}'.")
        sys.exit(0)

    has_failures = False
    for file in files:
        text = file.read_text(encoding="utf-8-sig")
        if args.repair != "none":
            raw_data = json.loads(text)
            repaired_result = repair_invoice(raw_data, tolerance=args.tolerance, mode=args.repair, rounding=args.rounding)
            repaired_result["preflight"] = verify(
                repaired_result["repaired"] if args.repair == "apply" else raw_data,
                tolerance=args.tolerance,
                profile=args.profile,
                compliance=args.compliance,
                rounding=args.rounding,
            ).to_dict()
            print(json.dumps(repaired_result, default=str, indent=2))
            continue
        try:
            result = verify(
                text,
                tolerance=args.tolerance,
                heal=args.heal,
                profile=args.profile,
                compliance=args.compliance,
                rounding=args.rounding,
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(2)
        inv = normalize_invoice(text)

        if args.format == "json":
            print(json.dumps(result.to_dict(), default=str, indent=2))
        elif args.format == "md":
            print(generate_markdown_report(result, inv))
        elif args.format == "html":
            print(generate_html_report(result, inv))
        elif args.format == "sarif":
            print(json.dumps({"version": "2.1.0", "runs": [{"tool": {"driver": {"name": "invcheck"}}, "results": [{"ruleId": i.rule_id, "level": "error" if i.severity.value == "CRITICAL" else "warning", "message": {"text": i.message}} for i in result.issues]}]}, indent=2))
        elif args.format == "github":
            for issue in result.issues:
                print(f"::{ 'error' if issue.severity.value == 'CRITICAL' else 'warning' } title={issue.rule_id }::{issue.message}")
        if not result.is_valid or (args.fail_on == "warning" and result.warnings > 0):
            has_failures = True
        if args.format != "text":
            continue

        # Check if rich is installed for enhanced display
        try:
            from rich.console import Console
            from rich.panel import Panel
            from rich.table import Table

            console = Console()
            border = "green" if result.is_valid else "red"
            console.print(
                Panel(
                    f"[bold]{'PASSED' if result.is_valid else 'FAILED'}[/bold] | "
                    f"File: [cyan]{file.name}[/cyan] | "
                    f"Risk: [magenta]{result.risk_score}/100[/magenta] | "
                    f"Total: {inv.grand_total} {inv.currency}",
                    title=f"Invoice Audit: {inv.invoice_number or 'Unknown'}",
                    border_style=border
                )
            )
            if result.issues:
                t = Table(show_header=True)
                t.add_column("Severity")
                t.add_column("Rule")
                t.add_column("Field")
                t.add_column("Message")
                for iss in result.issues:
                    color = "red" if iss.severity.value == "CRITICAL" else "yellow"
                    t.add_row(f"[{color}]{iss.severity.value}[/{color}]", iss.rule_id, iss.field, iss.message)
                console.print(t)
        except ImportError:
            # Fallback to zero-dependency ASCII renderer
            print(render_ascii_table(result, inv))

        if args.report:
            rep_path = Path(args.report)
            content = generate_html_report(result, inv) if rep_path.suffix.lower() == ".html" else generate_markdown_report(result, inv)
            rep_path.write_text(content, encoding="utf-8")
            print(f"Report written to {rep_path.resolve()}")

    sys.exit(1 if has_failures else 0)


if __name__ == "__main__":
    main()
