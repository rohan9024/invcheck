#!/usr/bin/env node
import * as fs from 'node:fs';
import * as path from 'node:path';
import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';
import { checkFile } from './ingestion.js';
import { matchDocuments } from './reconciliation.js';
import { applyPatches, suggestPatches } from './patches.js';
import { serveMcp } from './mcp.js';
import { runBuiltinBenchmark } from './benchmark.js';
import { renderHtml as renderHtmlReport } from './html.js';
import { toUblXml, toCiiXml } from './en16931.js';
import { generateFuzzSuite } from './fuzz.js';
import { installSkill, SKILL_TEXT } from './skill.js';
import { doctor } from './doctor.js';

function printHelp(): void {
  console.log(`
invcheck CLI — E-Invoice & Extraction Arithmetic Verifier (0-dep MIT)

Usage:
  npx invcheck <file.json> [options]
  npx invcheck convert <file> --to ubl|cii|json
  npx invcheck view <file> --out report.html
  npx invcheck skill install --target auto|all
  npx invcheck fuzz <file.json> --count 25
  npx invcheck doctor
  npx invcheck score <path> --format json|markdown|sarif|junit|svg
  npx invcheck diff <left.json> <right.json>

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
  if (args[0] === 'mcp') { if (args.includes('--help')) { printHelp(); return; } void serveMcp(); return; }
  if (args[0] === 'bench' || args[0] === 'eval') { runBench(args[1] && !args[1].startsWith('--') ? args[1] : undefined); return; }
  if (args[0] === 'doctor') { console.log(JSON.stringify(doctor(), null, 2)); return; }
  if (args[0] === 'score') { runScore(args.slice(1)); return; }
  if (args[0] === 'diff') { runDiff(args.slice(1)); return; }
  if (args[0] === 'skill') { runSkill(args.slice(1)); return; }
  if (args[0] === 'convert') { runConvert(args.slice(1)); return; }
  if (args[0] === 'view') { runView(args.slice(1)); return; }
  if (args[0] === 'fuzz') { runFuzz(args.slice(1)); return; }
  if (args[0] === 'match') {
    const invoice = JSON.parse(fs.readFileSync(path.resolve(args[1]), 'utf8')) as Record<string, unknown>;
    const purchaseOrder = JSON.parse(fs.readFileSync(path.resolve(args[2]), 'utf8')) as Record<string, unknown>;
    const goodsReceipt = args[3] ? JSON.parse(fs.readFileSync(path.resolve(args[3]), 'utf8')) as Record<string, unknown> : undefined;
    console.log(JSON.stringify(matchDocuments(invoice, purchaseOrder, goodsReceipt), null, 2)); return;
  }
  if (args[0] === 'hybrid') { console.log(JSON.stringify({ error: 'Use checkFile/verifyHybridPdf from the library for browser-safe hybrid audits.' }, null, 2)); return; }
  if (args[0] === 'scan') { runScan(args.slice(1)); return; }
  if (args[0] === 'verify') args.shift();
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
  const compliance = valueAfter(args, '--pack') ?? valueAfter(args, '--compliance') ?? 'generic';
  const mode = valueAfter(args, '--mode') as 'strict' | 'normalize' | 'repair' | undefined;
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
    compliance,
    mode: mode ?? 'strict',
    pack: compliance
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

  const report = checkFile(resolved, options);
  const norm = report.normalizedInvoice ?? normalizeInvoice(rawData);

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

function runBench(directory?: string): void {
  if (!directory) { console.log(JSON.stringify(runBuiltinBenchmark(), null, 2)); return; }
  const root = path.resolve(directory);
  const files = fs.readdirSync(root).filter(file => file.endsWith('.json'));
  let correct = 0; let truePositive = 0; let trueNegative = 0; let falsePositive = 0; let falseNegative = 0;
  for (const file of files) { const fixture = JSON.parse(fs.readFileSync(path.join(root, file), 'utf8')) as Record<string, unknown>; const observed = verifyNormalizedInvoice(normalizeInvoice(fixture)).isValid; const expected = Boolean((fixture.expected as Record<string, unknown>)?.is_valid); correct += Number(observed === expected); if (observed && expected) truePositive += 1; else if (!observed && !expected) trueNegative += 1; else if (observed) falsePositive += 1; else falseNegative += 1; }
  const accuracy = files.length ? correct / files.length : 0;
  console.log(JSON.stringify({ cases: files.length, correct, true_positive: truePositive, true_negative: trueNegative, false_positive: falsePositive, false_negative: falseNegative, accuracy, precision: truePositive / Math.max(1, truePositive + falsePositive), recall: truePositive / Math.max(1, truePositive + falseNegative), false_positive_rate: falsePositive / Math.max(1, falsePositive + trueNegative), benchmark: 'observed fixture measurements; not a model accuracy claim' }, null, 2));
}

function runScan(args: string[]): void {
  const root = path.resolve(args[0] ?? '.'); const files: string[] = [];
  const visit = (dir: string) => { for (const entry of fs.readdirSync(dir, { withFileTypes: true })) { const full = path.join(dir, entry.name); if (entry.isDirectory()) visit(full); else if (/\.(json|xml|csv|pdf|xlsx)$/i.test(entry.name)) files.push(full); } };
  visit(root);
  const reports = files.map(file => checkFile(file, { mode: (valueAfter(args, '--mode') as 'strict' | 'normalize' | 'repair' | undefined) ?? 'strict', pack: valueAfter(args, '--pack') }));
  const format = valueAfter(args, '--format') ?? 'json';
  if (format === 'sarif') {
    const results = reports.flatMap(report => report.errors.map(error => ({ ruleId: error.code, level: 'error', message: { text: error.message } })));
    console.log(JSON.stringify({ version: '2.1.0', '$schema': 'https://json.schemastore.org/sarif-2.1.0.json', runs: [{ tool: { driver: { name: 'invcheck' } }, results }] }, null, 2));
  } else if (format === 'junit') {
    const failures = reports.filter(report => !report.isValid).length;
    const cases = reports.map((report, index) => `<testcase classname="invcheck" name="document-${index}">${report.isValid ? '' : `<failure message="${escapeXml(report.errors.map(error => error.message).join('; '))}" />`}</testcase>`).join('');
    console.log(`<testsuite name="invcheck" tests="${reports.length}" failures="${failures}">${cases}</testsuite>`);
  } else if (format === 'csv') {
    const rows = ['document,valid,triage,rule_id,severity,field,message'];
    reports.forEach((report, index) => { if (!report.errors.length) rows.push(`${index},${report.isValid},${report.triage},,,,`); else report.errors.forEach(error => rows.push([index, report.isValid, report.triage, error.code, error.severity, error.field, error.message].map(csvCell).join(','))); });
    console.log(rows.join('\n'));
  } else {
    console.log(JSON.stringify(reports.map(report => report), null, 2));
  }
  if (reports.some(report => !report.isValid)) process.exitCode = 1;
}

function runSkill(args: string[]): void {
  if (args[0] === 'show') { console.log(SKILL_TEXT); return; }
  if (args[0] !== 'install') failUsage('skill expects show or install');
  const target = (valueAfter(args, '--target') ?? 'auto') as 'auto' | 'claude' | 'cursor' | 'codex' | 'copilot' | 'agents' | 'all';
  for (const destination of installSkill(target, valueAfter(args, '--dir') ?? '.')) console.log(destination);
}

function inputInvoice(file: string): Record<string, unknown> {
  const resolved = path.resolve(file); if (resolved.toLowerCase().endsWith('.json')) return JSON.parse(fs.readFileSync(resolved, 'utf8')) as Record<string, unknown>;
  const report = checkFile(resolved); if (!report.normalizedInvoice) throw new Error('source did not produce an invoice'); return report.normalizedInvoice.raw;
}

function runConvert(args: string[]): void {
  const input = args[0]; const target = valueAfter(args, '--to'); const profile = (valueAfter(args, '--profile') ?? 'en16931') as 'en16931' | 'xrechnung' | 'peppol' | 'factur-x'; if (!input || !target || !['ubl', 'cii', 'json'].includes(target)) failUsage('convert requires <input> --to ubl|cii|json');
  const invoice = inputInvoice(input); const output = target === 'ubl' ? toUblXml(invoice, profile as 'en16931' | 'xrechnung' | 'peppol') : target === 'cii' ? toCiiXml(invoice, (profile === 'peppol' ? 'en16931' : profile) as 'en16931' | 'xrechnung' | 'factur-x') : JSON.stringify(checkFile(path.resolve(input)).normalizedInvoice, null, 2); const out = valueAfter(args, '--out'); if (out) fs.writeFileSync(path.resolve(out), output); else console.log(output);
}

function runView(args: string[]): void { const input = args[0]; if (!input) failUsage('view requires a file'); const output = renderHtmlReport(checkFile(path.resolve(input)), { title: valueAfter(args, '--title'), privacyMode: args.includes('--privacy-mode'), redact: args.includes('--redact') }); const out = valueAfter(args, '--out') ?? input.replace(/\.[^.]+$/, '.html'); fs.writeFileSync(path.resolve(out), output); console.log(out); }

function runFuzz(args: string[]): void { const input = args[0]; if (!input) failUsage('fuzz requires a clean JSON invoice'); const count = Number(valueAfter(args, '--count') ?? 25); const seed = Number(valueAfter(args, '--seed') ?? 42); const outputDir = path.resolve(valueAfter(args, '--out-dir') ?? 'fuzz_out'); fs.mkdirSync(outputDir, { recursive: true }); const suite = generateFuzzSuite(inputInvoice(input), count, seed); suite.forEach(item => fs.writeFileSync(path.join(outputDir, `case_${String(item.case).padStart(4, '0')}.json`), JSON.stringify(item, null, 2))); console.log(JSON.stringify({ count: suite.length, out_dir: outputDir }, null, 2)); }

function scoreInputs(input: string): Record<string, unknown>[] {
  const resolved = path.resolve(input);
  if (fs.statSync(resolved).isDirectory()) return fs.readdirSync(resolved).filter(file => file.endsWith('.json')).map(file => JSON.parse(fs.readFileSync(path.join(resolved, file), 'utf8')) as Record<string, unknown>);
  if (resolved.toLowerCase().endsWith('.jsonl')) return fs.readFileSync(resolved, 'utf8').split(/\r?\n/).filter(Boolean).map(line => JSON.parse(line) as Record<string, unknown>);
  return [JSON.parse(fs.readFileSync(resolved, 'utf8')) as Record<string, unknown>];
}

function runScore(args: string[]): void {
  const input = args[0]; if (!input) failUsage('score requires a file, JSONL, or directory');
  const format = valueAfter(args, '--format') ?? 'table';
  const reports = scoreInputs(input).map(invoice => verifyNormalizedInvoice(normalizeInvoice(invoice), { pack: valueAfter(args, '--pack') }));
  const moneyAtRisk: Record<string, number> = {};
  reports.forEach(report => Object.entries(report.moneyAtRisk ?? {}).forEach(([currency, amount]) => { moneyAtRisk[currency] = (moneyAtRisk[currency] ?? 0) + Number(amount); }));
  const summary = { cases: reports.length, average_invcheck_score: reports.reduce((sum, report) => sum + (report.invcheckScore ?? report.score), 0) / Math.max(1, reports.length), money_at_risk: moneyAtRisk, worst_fields: reports.flatMap(report => [...report.errors, ...report.warnings].map(issue => issue.field)).slice(0, 10), verdicts: Object.fromEntries(['PASS', 'FAIL', 'INDETERMINATE'].map(verdict => [verdict, reports.filter(report => report.verdict === verdict).length])) };
  if (format === 'json') console.log(JSON.stringify(summary, null, 2));
  else if (format === 'markdown' || format === 'md') console.log(`# invcheck score\n\n${Object.entries(summary).map(([key, value]) => `- **${key}:** \`${JSON.stringify(value)}\``).join('\n')}`);
  else if (format === 'svg') console.log(`<svg xmlns="http://www.w3.org/2000/svg" width="260" height="32" role="img"><rect width="260" height="32" rx="6" fill="#16a34a"/><text x="12" y="21" fill="white">invcheck score ${summary.average_invcheck_score.toFixed(1)}</text></svg>`);
  else if (format === 'sarif') console.log(JSON.stringify({ version: '2.1.0', runs: [{ tool: { driver: { name: 'invcheck' } }, results: reports.flatMap(report => report.errors.map(error => ({ ruleId: error.code, level: 'error', message: { text: error.message } }))) }] }, null, 2));
  else if (format === 'junit') { const failures = reports.filter(report => report.verdict !== 'PASS').length; console.log(`<testsuite name="invcheck-score" tests="${reports.length}" failures="${failures}">${reports.map((report, index) => `<testcase classname="invcheck" name="document-${index}">${report.verdict === 'PASS' ? '' : `<failure message="${escapeXml(report.errors.map(error => error.message).join('; '))}" />`}</testcase>`).join('')}</testsuite>`); }
  else console.log(Object.entries(summary).map(([key, value]) => `${key}=${JSON.stringify(value)}`).join(' | '));
  process.exitCode = reports.every(report => report.verdict === 'PASS') ? 0 : 1;
}

function runDiff(args: string[]): void {
  if (!args[0] || !args[1]) failUsage('diff requires two JSON invoice files');
  const left = normalizeInvoice(JSON.parse(fs.readFileSync(path.resolve(args[0]), 'utf8')) as Record<string, unknown>);
  const right = normalizeInvoice(JSON.parse(fs.readFileSync(path.resolve(args[1]), 'utf8')) as Record<string, unknown>);
  const changes = Object.keys({ ...left, ...right }).filter(key => JSON.stringify((left as unknown as Record<string, unknown>)[key]) !== JSON.stringify((right as unknown as Record<string, unknown>)[key])).map(field => ({ field, left: (left as unknown as Record<string, unknown>)[field], right: (right as unknown as Record<string, unknown>)[field] }));
  console.log(JSON.stringify({ changes }, null, 2));
}

function escapeXml(value: string): string { return value.replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[char] ?? char)); }
function csvCell(value: unknown): string { const text = String(value ?? ''); return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text; }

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

// Keep the CLI subpath importable for library users and package smoke tests.
// The executable entry points still invoke run() when this file is launched.
const invokedAsCli = /(?:^|[\\/])(?:cli|invcheck|invcheck-mcp)(?:\.js)?$/.test(process.argv[1] ?? '');
if (invokedAsCli) run();
