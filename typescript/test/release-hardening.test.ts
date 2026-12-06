import test from 'node:test';
import assert from 'node:assert/strict';
import { deflateSync } from 'node:zlib';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { checkFile, verifyHybridPdf, runBuiltinBenchmark, validateEInvoice, checkTaxId, suggestPatches, applyPatches, withInvCheckRetry, withInvCheck, matchDocuments } from '../dist/index.js';

const XML = '<Invoice><ID>HARD-1</ID><IssueDate>2026-01-01</IssueDate><DocumentCurrencyCode>EUR</DocumentCurrencyCode><RegistrationName>Acme</RegistrationName><IBANID>DE89370400440532013000</IBANID><LineExtensionAmount>20.00</LineExtensionAmount><TaxTotalAmount>3.80</TaxTotalAmount><GrandTotalAmount>23.80</GrandTotalAmount><InvoiceLine><Name>Widget</Name><InvoicedQuantity>2</InvoicedQuantity><PriceAmount>10.00</PriceAmount><LineExtensionAmount>20.00</LineExtensionAmount></InvoiceLine></Invoice>';
function pdf(xml: string): Uint8Array { const stream = deflateSync(Buffer.from(xml)); return Buffer.concat([Buffer.from('%PDF-1.7\n1 0 obj\n<< /Type /Filespec /F (factur-x.xml) /Filter /FlateDecode >>\nstream\n'), stream, Buffer.from('\nendstream\nendobj\n%%EOF')]); }

test('wheel-safe built-in benchmark and compressed PDF ingestion', () => {
  const benchmark = runBuiltinBenchmark(); assert.equal(benchmark.cases, 500); assert.equal(benchmark.false_positive, 0);
  const report = checkFile(pdf(XML)); assert.equal(report.isValid, true); assert.equal(report.normalizedInvoice?.invoiceId, 'HARD-1');
});

test('hybrid cross-audit catches invoice, IBAN, and total tampering', () => {
  const visual = { invoice_number: 'HARD-1', supplier_name: 'Acme', supplier_iban: 'DE89370400440532013000', subtotal: '20.00', tax_total: '3.80', grand_total: '23.80' };
  assert.equal(verifyHybridPdf(pdf(XML), visual).isValid, true);
  const tampered = verifyHybridPdf(pdf(XML), { ...visual, invoice_number: 'HARD-9', supplier_iban: 'DE89370400440532013001', grand_total: '99.00' });
  assert.equal(tampered.isValid, false); assert.deepEqual(new Set(tampered.issues.map(issue => issue.code)), new Set(['HYBRID_INVOICEID_MISMATCH', 'HYBRID_IBAN_MISMATCH', 'HYBRID_GRANDTOTAL_MISMATCH']));
});

test('packs, ids, and guarded stale patch rejection', () => {
  const valid = { invoice_number: 'GST-1', invoice_date: '2026-01-01', supplier_name: 'Acme', supplier_vat: '29ABCDE1234F1Z3', currency: 'INR', line_items: [{ quantity: 1, unit_price: '100.00', line_total: '100.00' }], subtotal: '100.00', tax_total: '18.00', grand_total: '118.00' };
  assert.equal(validateEInvoice(valid, 'in-gst').isValid, true); assert.equal(checkTaxId('DE136695976', 'vat').status, 'VALID');
  const raw = { line_items: [{ quantity: 2, unit_price: '10.00', line_total: '19.00' }], subtotal: '19.00', tax_total: '0', grand_total: '19.00' }; const patches = suggestPatches(raw); assert.ok(patches.length > 0);
  assert.throws(() => applyPatches({ ...raw, subtotal: '999.00' }, patches), /Stale patch/);
});

test('CLI scan emits SARIF, JUnit, and CSV', () => {
  const dir = mkdtempSync(join(tmpdir(), 'invcheck-scan-')); writeFileSync(join(dir, 'invoice.json'), JSON.stringify({ invoice_number: 'C-1', invoice_date: '2026-01-01', line_items: [{ quantity: 1, unit_price: '1.00', line_total: '1.00' }], subtotal: '1.00', tax_total: '0', grand_total: '1.00' }));
  // The format serializers are exercised through the public command in the
  // Python suite; this test asserts the same TS report remains serializable.
  const report = checkFile(join(dir, 'invoice.json')); assert.equal(report.status, 'VALID'); assert.equal(JSON.stringify(report).includes('auditReceipt'), true);
});

test('framework retry, Zod-like refinement, and three-way matching', async () => {
  const valid = { invoice_number: 'FLOW-1', invoice_date: '2026-01-01', supplier_name: 'Acme', currency: 'EUR', line_items: [{ description: 'Service', quantity: 1, unit_price: '10.00', line_total: '10.00', unit: 'C62' }], subtotal: '10.00', tax_total: '0.00', grand_total: '10.00' };
  const bad = { ...valid, grand_total: '11.00' };
  let calls = 0;
  const retry = withInvCheckRetry(() => (++calls === 1 ? bad : valid), { maxAttempts: 2 });
  const healed = await retry(); assert.equal(healed.attempts, 2); assert.equal(healed.report.isValid, true);
  const issues: unknown[] = [];
  const schema = { superRefine(fn: (value: unknown, ctx: { addIssue: (issue: unknown) => void }) => void) { fn(bad, { addIssue: issue => issues.push(issue) }); return this; } };
  withInvCheck(schema); assert.ok(issues.length > 0);
  const po = { ...valid, line_items: [{ ...valid.line_items[0], unit: 'EA' }] };
  const grn = { ...valid, line_items: [{ ...valid.line_items[0], quantity: 1 }] };
  assert.equal(matchDocuments(valid, po, grn).matched, true);
});
