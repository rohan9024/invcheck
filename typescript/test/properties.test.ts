import test from 'node:test';
import assert from 'node:assert/strict';
import { verifyInvoice } from '../src/index.js';

test('generated valid invoices pass and verification is immutable', () => {
  for (let qty = 1; qty <= 20; qty++) for (let cents = 1; cents < 100; cents += 11) {
    const unit = `${Math.floor(cents / 100)}.${String(cents % 100).padStart(2, '0')}`;
    const totalCents = BigInt(qty) * BigInt(cents); const total = `${totalCents / 100n}.${String(totalCents % 100n).padStart(2, '0')}`;
    const payload = { invoice_number: 'PROP', invoice_date: '2026-01-01', line_items: [{ quantity: String(qty), unit_price: unit, line_total: total }], subtotal: total, tax_total: '0', grand_total: total };
    const original = JSON.stringify(payload); assert.equal(verifyInvoice(payload).isValid, true); assert.equal(JSON.stringify(payload), original);
  }
});

test('monetary perturbations fail deterministically', () => {
  for (let cents = 1; cents < 100; cents += 13) {
    const unit = `${Math.floor(cents / 100)}.${String(cents % 100).padStart(2, '0')}`; const totalCents = 3n * BigInt(cents); const total = `${totalCents / 100n}.${String(totalCents % 100n).padStart(2, '0')}`; const bad = totalCents + 10n; const badTotal = `${bad / 100n}.${String(bad % 100n).padStart(2, '0')}`; const payload = { invoice_number: 'PROP', invoice_date: '2026-01-01', line_items: [{ quantity: '3', unit_price: unit, line_total: total }], subtotal: total, tax_total: '0', grand_total: badTotal };
    const a = verifyInvoice(payload), b = verifyInvoice(payload); assert.equal(a.isValid, false); assert.deepEqual(a, b);
  }
});
