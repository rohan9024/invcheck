import test from 'node:test';
import assert from 'node:assert/strict';
import fc from 'fast-check';
import { verifyInvoice } from '../src/index.js';

test('fast-check valid invoice property', () => {
  fc.assert(fc.property(fc.integer({ min: 1, max: 20 }), fc.integer({ min: 1, max: 9999 }), (qty, cents) => {
    const unit = `${Math.floor(cents / 100)}.${String(cents % 100).padStart(2, '0')}`;
    const total = BigInt(qty) * BigInt(cents);
    const totalText = `${total / 100n}.${String(total % 100n).padStart(2, '0')}`;
    const payload = { invoice_number: 'FC', invoice_date: '2026-01-01', line_items: [{ quantity: String(qty), unit_price: unit, line_total: totalText }], subtotal: totalText, tax_total: '0', grand_total: totalText };
    assert.equal(verifyInvoice(payload).isValid, true);
  }));
});
