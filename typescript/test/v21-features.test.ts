import test from 'node:test';
import assert from 'node:assert/strict';
import { checkFile, toUblXml, toCiiXml, renderHtml, toDatevExtf, reconcilePayouts, generateFuzzSuite, analyzeInvoiceBatch, toOtelAttributes, toW3cProv, doctor } from '../dist/index.js';

const INVOICE = { invoice_number: 'V21-1', invoice_date: '2026-01-01', currency: 'EUR', supplier_name: 'Acme <Books>', supplier_iban: 'DE89370400440532013000', line_items: [{ description: 'Service', quantity: 1, unit_price: '100.00', line_total: '100.00' }], subtotal: '100.00', tax_total: '19.00', grand_total: '119.00' };

test('v2.1 XML generators round trip and HTML escapes untrusted data', () => {
  const ubl = toUblXml(INVOICE, 'peppol'); const cii = toCiiXml(INVOICE, 'factur-x');
  assert.equal(checkFile(ubl, { pack: 'eu-peppol' }).isValid, true); assert.equal(checkFile(cii, { pack: 'eu-de' }).isValid, true);
  const html = renderHtml(INVOICE); assert.ok(html.includes('Acme &lt;Books&gt;')); assert.equal(html.includes('<script>'), false);
});

test('v2.1 accounting, fuzz, forensic, telemetry, and doctor surfaces', () => {
  assert.ok(toDatevExtf([{ ...INVOICE, invoice_number: '=FORMULA' }]).includes("'=FORMULA"));
  assert.equal(reconcilePayouts([INVOICE], [{ reference: 'V21-1', amount: '119.00', currency: 'EUR' }]).summary.matched, 1);
  assert.equal(generateFuzzSuite(INVOICE, 11).length, 11);
  assert.equal(analyzeInvoiceBatch([INVOICE]).benford.status, 'insufficient_sample');
  const report = checkFile(JSON.stringify(INVOICE)); const attrs = toOtelAttributes(report); assert.equal(attrs['invcheck.version'], '2.1.0'); assert.ok(toW3cProv(report).entity);
  assert.equal(doctor().version, '2.1.0');
});
