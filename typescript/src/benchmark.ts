import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';

export function benchmarkCases(count = 500): Array<Record<string, unknown>> {
  return Array.from({ length: count }, (_, index) => {
    const quantity = (index % 5) + 1; const price = `${(index % 17) + 1}.${String(index % 100).padStart(2, '0')}`; const total = (quantity * Number(price)).toFixed(2); const invalid = index % 4 === 0; const declared = (Number(total) + (invalid ? 0.05 : 0)).toFixed(2);
    return { invoice_number: `BUILTIN-${String(index).padStart(4, '0')}`, invoice_date: '2026-01-01', currency: 'EUR', line_items: [{ description: `Fixture item ${index}`, quantity: String(quantity), unit_price: price, line_total: total }], subtotal: declared, tax_total: '0.00', grand_total: declared, expected: { is_valid: !invalid } };
  });
}

export function runBuiltinBenchmark() {
  const cases = benchmarkCases(); let truePositive = 0; let trueNegative = 0; let falsePositive = 0; let falseNegative = 0;
  for (const fixture of cases) { const observed = verifyNormalizedInvoice(normalizeInvoice(fixture)).isValid; const expected = Boolean((fixture.expected as Record<string, unknown>).is_valid); if (observed && expected) truePositive += 1; else if (!observed && !expected) trueNegative += 1; else if (observed) falsePositive += 1; else falseNegative += 1; }
  const correct = truePositive + trueNegative; const total = cases.length;
  return { cases: total, correct, true_positive: truePositive, true_negative: trueNegative, false_positive: falsePositive, false_negative: falseNegative, accuracy: correct / total, precision: truePositive / Math.max(1, truePositive + falsePositive), recall: truePositive / Math.max(1, truePositive + falseNegative), false_positive_rate: falsePositive / Math.max(1, falsePositive + trueNegative), benchmark: 'observed built-in tarball-safe measurements; not a model accuracy claim' };
}
