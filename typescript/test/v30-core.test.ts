import assert from 'node:assert/strict';
import test from 'node:test';
import { InvoiceVerifier, buildEvidenceGraph, normalizeInvoice, reconcileExtractors, verifyInvoice } from '../src/index.js';

test('v3 aliases pass without compliance metadata', () => {
  const report = verifyInvoice({ subtotal: 300, tax: 57, total: 357 });
  assert.equal(report.isValid, true);
  assert.equal(report.verdict, 'PASS');
  assert.equal(report.riskVerdict, 'PASS');
  assert.equal(report.invcheckScore, 100);
});

test('v3 wrapper metadata is preserved', () => {
  const payload = { invoice: { subtotal: 300, tax: 57, total: 357, seller: 'Acme' }, extractor_name: 'fixture' };
  const normalized = normalizeInvoice(payload);
  const report = verifyInvoice(payload);
  assert.equal(report.isValid, true);
  assert.equal(normalized.supplierName, 'Acme');
  assert.equal(normalized.raw, payload);
  assert.equal(normalized.provenance?.wrapper_metadata && (normalized.provenance.wrapper_metadata as Record<string, unknown>).extractor_name, 'fixture');
});

test('v3 compliance metadata is opt-in', () => {
  const payload = { subtotal: 300, tax: 57, total: 357, seller: 'Acme' };
  assert.equal(verifyInvoice(payload).verdict, 'PASS');
  assert.equal(verifyInvoice(payload, { pack: 'eu-de' }).verdict, 'FAIL');
});

test('v3 missing total is indeterminate', () => {
  const report = verifyInvoice({ subtotal: 300, tax: 57 });
  assert.equal(report.isValid, false);
  assert.equal(report.verdict, 'INDETERMINATE');
  assert.equal(report.riskVerdict, 'REVIEW_REQUIRED');
});

test('v3 evidence graph and dual extractor referee expose disagreements', () => {
  const left = { ...({ subtotal: 100, tax: 19, total: 119, seller: 'Acme' }) };
  const right = { ...left, total: 120 };
  const result = reconcileExtractors(left, right, 'ocr', 'vlm');
  assert.equal(result.agreement, false);
  assert.ok((result.disagreements as Array<Record<string, unknown>>).some(item => item.field === 'grandTotal'));
  assert.match(String(result.warning), /ground-truth/);
  assert.equal(buildEvidenceGraph(left, [right]).evidenceGrounded, false);
});

test('v3 payment firewall binds authorization to the invoice', () => {
  const invoice = { invoice_number: 'INV-1', supplier_name: 'Acme', supplier_iban: 'DE89370400440532013000', subtotal: 100, tax: 19, total: 119 };
  const verifier = new InvoiceVerifier('test-secret');
  const approved = verifier.authorize(invoice);
  assert.equal(approved.decision, 'APPROVED');
  assert.equal(verifier.verifyAuthorizationToken(approved.token, invoice).valid, true);
  assert.throws(() => verifier.verifyAuthorizationToken(approved.token, { ...invoice, total: 120 }), /TOKEN_REPLAY_DETECTED|TOKEN_BINDING_MISMATCH/);
});
