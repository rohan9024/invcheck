#!/usr/bin/env node
import * as fs from 'node:fs';
import * as path from 'node:path';
import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';
import { applyPatches, suggestPatches } from './patches.js';
import { serveMcp } from './mcp.js';

function printHelp(): void {
  console.log(`
invcheck CLI — E-Invoice & Extraction Arithmetic Verifier (0-dep MIT)

Usage:
  npx invcheck <file.json> [options]

Options:
  --profile <n>    invoice|receipt|purchase_order|credit_note|expense_report|goods_receipt
  --repair <mode>  suggest|apply (bare --repair means suggest with warning)
  --out <file>     Write repaired JSON to specified output path
  --tolerance <n>  Rounding tolerance threshold (default: 0.01)
  --rounding <m>   half_up|half_even
  --format <f>     text|json|md|html|sarif|github
  --mcp            Run the MCP stdio server
  --quiet          Output pure JSON result only
  --help           Show this manual
  `);
}

function run(): void {
  const args = process.argv.slice(2);
  const executableName = path.basename(process.argv[1] ?? '').toLowerCase();
  if (args.includes('--mcp') || executableName.includes('invcheck-mcp')) { void serveMcp(); return; }
  if (args.length === 0 || args.includes('--help')) {
    printHelp();
    process.exit(0);
  }

  const filePath = args[0];
  const repairIndex = args.indexOf('--repair');
  const isRepair = repairIndex !== -1;
  const repairMode = isRepair && args[repairIndex + 1] && !args[repairIndex + 1].startsWith('--') ? args[repairIndex + 1] : 'suggest';
  const isQuiet = args.includes('--quiet');
  const outIdx = args.indexOf('--out');
  const outPath = outIdx !== -1 ? args[outIdx + 1] : undefined;
  const toleranceIndex = args.indexOf('--tolerance');
  const tolerance = toleranceIndex !== -1 ? args[toleranceIndex + 1] : '0.01';
  const formatIndex = args.indexOf('--format');
  const format = formatIndex !== -1 ? args[formatIndex + 1] : 'text';
  const profile = valueAfter(args, '--profile') ?? 'invoice';
  const compliance = valueAfter(args, '--compliance') ?? 'generic';
  const roundingName = valueAfter(args, '--rounding') ?? 'half_up';
  const failOn = valueAfter(args, '--fail-on') ?? 'error';

  if (!['suggest', 'apply'].includes(repairMode)) failUsage(`Unsupported --repair mode: ${repairMode}`);
  if (!['half_up', 'half_even'].includes(roundingName)) failUsage(`Unsupported --rounding mode: ${roundingName}`);
  if (!['text', 'json', 'md', 'html', 'sarif', 'github'].includes(format)) failUsage(`Unsupported --format: ${format}`);
  if (!['error', 'warning'].includes(failOn)) failUsage(`Unsupported --fail-on mode: ${failOn}`);

  const options = {
    tolerance,
    roundingMode: roundingName === 'half_even' ? 'HALF_EVEN' as const : 'HALF_UP' as const,
    profile,
    compliance
  };

  const resolved = path.resolve(process.cwd(), filePath);
  if (!fs.existsSync(resolved)) {
    console.error(`[invcheck error] File not found: ${filePath}`);
    process.exit(1);
  }

  let rawData: Record<string, unknown>;
  try {
    rawData = JSON.parse(fs.readFileSync(resolved, 'utf-8'));
  } catch (err) {
    console.error(`[invcheck error] Invalid JSON in ${filePath}:`, err);
    process.exit(1);
  }

  if (isRepair) {
    if (repairIndex !== -1 && (!args[repairIndex + 1] || args[repairIndex + 1].startsWith('--')) && !isQuiet) {
      console.error('[invcheck warning] Bare --repair is deprecated; treating it as --repair suggest.');
    }
    const patches = suggestPatches(rawData, options);
    const repaired = repairMode === 'apply' ? applyPatches(rawData, patches) : rawData;
    const preflight = verifyNormalizedInvoice(normalizeInvoice(repaired), options);
    const result = {
      mode: repairMode,
      patches,
      repaired,
      was_repaired: patches.length > 0,
      preflight,
      ...(repairMode === 'apply' ? { reverified: preflight } : {})
    };
    if (outPath) {
      fs.writeFileSync(path.resolve(process.cwd(), outPath), JSON.stringify(repairMode === 'apply' ? repaired : result, null, 2));
      if (!isQuiet) console.log(`✓ Healed JSON written to ${outPath}`);
    } else {
      console.log(JSON.stringify(result, null, 2));
    }
    process.exit(0);
  }

  const norm = normalizeInvoice(rawData);
  const report = verifyNormalizedInvoice(norm, options);

  if (format === 'json' || isQuiet) {
    console.log(JSON.stringify(report, null, 2));
  } else if (format === 'md') {
    console.log(renderMarkdown(report));
  } else if (format === 'html') {
    console.log(renderHtml(report));
  } else if (format === 'sarif') {
    console.log(JSON.stringify({ version: '2.1.0', runs: [{ tool: { driver: { name: 'invcheck' } }, results: report.errors.map(e => ({ ruleId: e.code, level: 'error', message: { text: e.message } })) }] }, null, 2));
  } else if (format === 'github') {
    report.errors.forEach(e => console.log(`::error title=${e.code}::${e.message}`));
  } else {
    console.log(`\n=== invcheck Verification Report ===`);
    console.log(`Status:  ${report.isValid ? '✓ VALID' : '✗ DISCREPANCIES DETECTED'}`);
    console.log(`Score:   ${report.score}/100`);
    console.log(`Subtotal: ${report.summary.computedSubtotal} | Grand Total: ${report.summary.computedGrandTotal}`);

    if (report.errors.length > 0) {
      console.log(`\nErrors (${report.errors.length}):`);
      report.errors.forEach(e => console.log(`  ✗ [${e.code}] ${e.field}: ${e.message}`));
    }
    if (report.warnings.length > 0) {
      console.log(`\nWarnings (${report.warnings.length}):`);
      report.warnings.forEach(w => console.log(`  ! [${w.code}] ${w.field}: ${w.message}`));
    }
  }

  process.exit(report.isValid ? (report.warnings.length > 0 && failOn === 'warning' ? 1 : 0) : 1);
}

function valueAfter(args: string[], flag: string): string | undefined {
  const index = args.indexOf(flag);
  return index !== -1 && args[index + 1] && !args[index + 1].startsWith('--') ? args[index + 1] : undefined;
}

function failUsage(message: string): never {
  console.error(`[invcheck usage error] ${message}`);
  process.exit(2);
}

function renderMarkdown(report: ReturnType<typeof verifyNormalizedInvoice>): string {
  const lines = [`# invcheck report`, ``, `- Status: **${report.isValid ? 'VALID' : 'INVALID'}**`, `- Score: ${report.score}/100`, `- Computed subtotal: ${report.summary.computedSubtotal}`, `- Computed tax: ${report.summary.computedTaxTotal}`, `- Computed total: ${report.summary.computedGrandTotal}`, ``];
  for (const issue of [...report.errors, ...report.warnings]) lines.push(`- **${issue.severity}** \`${issue.code}\` — ${issue.field}: ${issue.message}`);
  return `${lines.join('\n')}\n`;
}

function renderHtml(report: ReturnType<typeof verifyNormalizedInvoice>): string {
  const status = report.isValid ? 'VALID' : 'INVALID';
  const issues = [...report.errors, ...report.warnings].map((issue) => `<li><strong>${escapeHtml(issue.severity)}</strong> <code>${escapeHtml(issue.code)}</code> — ${escapeHtml(issue.field)}: ${escapeHtml(issue.message)}</li>`).join('');
  return `<!doctype html><meta charset="utf-8"><title>invcheck report</title><h1>invcheck report</h1><p>Status: <strong>${status}</strong> · Score: ${report.score}/100</p><p>Subtotal: ${report.summary.computedSubtotal} · Tax: ${report.summary.computedTaxTotal} · Total: ${report.summary.computedGrandTotal}</p><ul>${issues}</ul>`;
}

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[char] ?? char));
}

run();
