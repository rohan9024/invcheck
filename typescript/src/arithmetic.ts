import { InvCheckOptions, NormalizedInvoice, ValidationError, VerificationReport } from './types.js';
import { PreciseDecimal } from './decimal.js';
import { validateABN, validateGermanVAT, validateIBAN, validateUKVAT, validateUSEIN } from './checksums.js';
import { currencyMinorUnits } from './currency.js';
import { PROFILES } from './profiles.js';
import { makeAuditReceipt } from './audit.js';
import { validateEInvoice } from './en16931.js';

/**
 * Deterministic Arithmetic & E-Invoice Verifier.
 */
export function verifyNormalizedInvoice(
  inv: NormalizedInvoice,
  options: InvCheckOptions = {}
): VerificationReport {
  const tolerance = PreciseDecimal.from(options.tolerance ?? '0.01');
  const rounding = options.roundingMode ?? 'HALF_UP';
  const decimals = currencyMinorUnits(options.currency ?? inv.currency);
  const errors: ValidationError[] = [];
  const warnings: ValidationError[] = [];

  const profileName = options.profile;
  const profile = profileName ? PROFILES[profileName as keyof typeof PROFILES] : undefined;
  if (profileName && !profile) throw new Error(`Unknown document profile: ${profileName}`);
  const compliance = options.compliance ?? options.pack ?? 'generic';
  if (!['generic', 'en16931', 'peppol', 'xrechnung', 'eu', 'eu-de', 'eu-fr', 'eu-peppol', 'in-gst'].includes(compliance)) {
    throw new Error(`Unknown compliance profile: ${compliance}`);
  }
  if (profile && profile.requiresNumber && !inv.invoiceId) {
    errors.push({ code: 'PROFILE_REQUIRED_NUMBER', field: 'invoiceId', severity: 'ERROR', message: `${profileName} profile requires an invoice number` });
  }
  if (profile && profile.requiresDate && !inv.invoiceDate) {
    errors.push({ code: 'PROFILE_REQUIRED_DATE', field: 'invoiceDate', severity: 'ERROR', message: `${profileName} profile requires an invoice date` });
  }
  if (compliance !== 'generic' && inv.taxTotal !== undefined && taxBreakdownMissing(inv)) {
    warnings.push({ code: 'COMPLIANCE_TAX_BREAKDOWN_MISSING', field: 'taxBrackets', severity: 'WARNING', message: `${compliance} compliance profile expects an explicit tax breakdown when tax is declared` });
  }
  if (compliance !== 'generic') {
    const pack = validateEInvoice(inv, compliance);
    for (const finding of pack.findings) {
      if (finding.severity === 'fatal') errors.push({ code: String(finding.ruleId), field: String(finding.path), severity: 'ERROR', message: String(finding.message), expected: finding.expected == null ? undefined : String(finding.expected), actual: finding.actual == null ? undefined : String(finding.actual) });
    }
  }

  const items = Array.isArray(inv.items) ? inv.items : [];
  const taxBrackets = Array.isArray(inv.taxBrackets) ? inv.taxBrackets : [];
  const identifiers = inv.identifiers ?? {};

  // 1. Line Item Verification: qty * unitPrice - discount == lineTotal
  let computedSubtotal = PreciseDecimal.from(0);

  items.forEach((item, idx) => {
    const qty = PreciseDecimal.from(item.quantity);
    const price = PreciseDecimal.from(item.unitPrice);
    const lineTotal = PreciseDecimal.from(item.lineTotal);

    let expected = qty.mul(price);

    if (item.discountRate && PreciseDecimal.from(item.discountRate).isPositive()) {
      const discFactor = PreciseDecimal.from(1).sub(
        PreciseDecimal.from(item.discountRate).div(PreciseDecimal.from(100))
      );
      expected = expected.mul(discFactor);
    } else if (item.discountAmount && PreciseDecimal.from(item.discountAmount).isPositive()) {
      expected = expected.sub(PreciseDecimal.from(item.discountAmount));
    }

    expected = expected.round(decimals, rounding);

    if (expected.sub(lineTotal).abs().compare(tolerance) > 0) {
      errors.push({
        code: 'LINE_ITEM_TOTAL_MISMATCH',
        field: `items[${idx}].lineTotal`,
        severity: 'ERROR',
        message: `Line item #${idx + 1} (${item.description || 'Item'}) total ${lineTotal.toFixed(2)} does not match qty(${item.quantity}) * price(${item.unitPrice}) = ${expected.toFixed(2)}`,
        expected: expected.toFixed(decimals),
        actual: lineTotal.toFixed(decimals),
        discrepancy: lineTotal.sub(expected).toFixed(decimals)
      });
    }

    computedSubtotal = computedSubtotal.add(lineTotal);
  });

    computedSubtotal = computedSubtotal.round(decimals, rounding);

  // 2. Subtotal Check: sum(items.lineTotal) == subtotal
  if (inv.subtotal !== undefined && items.length > 0) {
    const subtotal = PreciseDecimal.from(inv.subtotal).round(decimals, rounding);
    if (computedSubtotal.sub(subtotal).abs().compare(tolerance) > 0) {
      errors.push({
        code: 'SUBTOTAL_MISMATCH',
        field: 'subtotal',
        severity: 'ERROR',
        message: `Extracted subtotal ${subtotal.toFixed(2)} does not equal sum of line totals ${computedSubtotal.toFixed(2)}`,
        expected: computedSubtotal.toFixed(decimals),
        actual: subtotal.toFixed(decimals),
        discrepancy: subtotal.sub(computedSubtotal).toFixed(decimals)
      });
    }
  }

  // 3. Tax Brackets Check
  let computedTaxTotal = PreciseDecimal.from(0);
  if (taxBrackets.length > 0) {
    taxBrackets.forEach((tb, idx) => {
      const basis = PreciseDecimal.from(tb.basis);
      const rate = PreciseDecimal.from(tb.rate);
      const actualTax = PreciseDecimal.from(tb.amount).round(decimals, rounding);

      const expectedTax = basis.mul(rate.div(PreciseDecimal.from(100))).round(decimals, rounding);
      if (expectedTax.sub(actualTax).abs().compare(tolerance) > 0) {
        errors.push({
          code: 'TAX_BRACKET_MISMATCH',
          field: `taxBrackets[${idx}].amount`,
          severity: 'ERROR',
          message: `Tax bracket #${idx + 1} (${tb.rate}%) amount ${actualTax.toFixed(2)} does not match basis(${tb.basis}) * rate = ${expectedTax.toFixed(2)}`,
          expected: expectedTax.toFixed(decimals),
          actual: actualTax.toFixed(decimals),
          discrepancy: actualTax.sub(expectedTax).toFixed(decimals)
        });
      }
      computedTaxTotal = computedTaxTotal.add(actualTax);
    });
  } else if (inv.taxTotal !== undefined) {
    computedTaxTotal = PreciseDecimal.from(inv.taxTotal).round(decimals, rounding);
  }

  computedTaxTotal = computedTaxTotal.round(decimals, rounding);

  // 4. Grand Total Check: subtotal + tax + shipping - discount == grandTotal
  let computedGrandTotal = (inv.subtotal !== undefined ? PreciseDecimal.from(inv.subtotal) : computedSubtotal)
    .add(computedTaxTotal);

  if (inv.shippingAmount) {
    computedGrandTotal = computedGrandTotal.add(PreciseDecimal.from(inv.shippingAmount));
  }
  if (inv.discountAmount) {
    computedGrandTotal = computedGrandTotal.sub(PreciseDecimal.from(inv.discountAmount));
  }
  computedGrandTotal = computedGrandTotal.round(decimals, rounding);

  if (inv.grandTotal !== undefined) {
    const extractedGrandTotal = PreciseDecimal.from(inv.grandTotal).round(decimals, rounding);
    if (computedGrandTotal.sub(extractedGrandTotal).abs().compare(tolerance) > 0) {
      errors.push({
        code: 'GRAND_TOTAL_MISMATCH',
        field: 'grandTotal',
        severity: 'ERROR',
        message: `Extracted grand total ${extractedGrandTotal.toFixed(2)} does not equal computed total ${computedGrandTotal.toFixed(2)} (subtotal + tax + shipping - discounts)`,
        expected: computedGrandTotal.toFixed(decimals),
        actual: extractedGrandTotal.toFixed(decimals),
        discrepancy: extractedGrandTotal.sub(computedGrandTotal).toFixed(decimals)
      });
    }
  } else {
    errors.push({
      code: 'INDETERMINATE_MISSING_TOTAL',
      field: 'grandTotal',
      severity: 'ERROR',
      message: `Cannot verify invoice: grand total is missing. Need subtotal + tax + shipping - discount = total`,
      expected: computedGrandTotal.toFixed(decimals)
    });
  }

  // 5. Payment Due Check: paid + due == grandTotal
  if (inv.amountPaid !== undefined && inv.amountDue !== undefined && inv.grandTotal !== undefined) {
    const paid = PreciseDecimal.from(inv.amountPaid);
    const due = PreciseDecimal.from(inv.amountDue);
    const total = PreciseDecimal.from(inv.grandTotal);
    const withholding = PreciseDecimal.from(inv.withholdingTax ?? '0').add(PreciseDecimal.from(inv.retentionAmount ?? '0'));
    const paymentSum = paid.add(due).add(withholding).round(decimals, rounding);

    if (paymentSum.sub(total).abs().compare(tolerance) > 0) {
      warnings.push({
        code: 'PAYMENT_BALANCE_MISMATCH',
        field: 'amountDue',
        severity: 'WARNING',
        message: `Amount paid (${paid.toFixed(decimals)}) + withholding (${withholding.toFixed(decimals)}) + amount due (${due.toFixed(decimals)}) does not equal total (${total.toFixed(decimals)})`,
        expected: total.sub(paid).sub(withholding).toFixed(decimals),
        actual: due.toFixed(decimals)
      });
    }
  }

  // 6. Checksum Verifications
  if (options.strictIdentifiers !== false && identifiers) {
    const { iban, vatId, ein, abn } = identifiers;

    if (iban && !validateIBAN(iban)) {
      errors.push({
        code: 'INVALID_IBAN_CHECKSUM',
        field: 'identifiers.iban',
        severity: 'ERROR',
        message: `IBAN '${iban}' failed ISO 7064 Mod 97-10 checksum verification`,
        actual: iban
      });
    }

    if (vatId) {
      const cleanVat = vatId.toUpperCase().replace(/[\s-]/g, '');
      if (cleanVat.startsWith('DE') && !validateGermanVAT(cleanVat)) {
        errors.push({
          code: 'INVALID_GERMAN_VAT',
          field: 'identifiers.vatId',
          severity: 'ERROR',
          message: `German VAT '${vatId}' failed ISO 7064 Mod 11, 10 checksum`,
          actual: vatId
        });
      } else if (cleanVat.startsWith('GB') && !validateUKVAT(cleanVat)) {
        errors.push({
          code: 'INVALID_UK_VAT',
          field: 'identifiers.vatId',
          severity: 'ERROR',
          message: `UK VAT '${vatId}' failed Modulo 97 checksum`,
          actual: vatId
        });
      }
    }

    if (ein && !validateUSEIN(ein)) {
      warnings.push({
        code: 'INVALID_US_EIN_PREFIX',
        field: 'identifiers.ein',
        severity: 'WARNING',
        message: `US EIN '${ein}' contains an unrecognized IRS campus prefix`,
        actual: ein
      });
    }

    if (abn && !validateABN(abn)) {
      errors.push({
        code: 'INVALID_ABN_CHECKSUM',
        field: 'identifiers.abn',
        severity: 'ERROR',
        message: `Australian ABN '${abn}' failed Modulo 89 checksum verification`,
        actual: abn
      });
    }
  }

  // Compute confidence score
  const totalChecks = items.length + 3 + (identifiers.iban ? 1 : 0);
  const penalty = errors.length * 25 + warnings.length * 5;
  const score = Math.max(0, Math.min(100, 100 - (penalty / Math.max(1, totalChecks)) * 10));

  const indeterminate = errors.some(error => error.code === 'INDETERMINATE_MISSING_TOTAL');
  const verdict = indeterminate ? 'INDETERMINATE' : (errors.length > 0 ? 'FAIL' : 'PASS');
  const riskVerdict = indeterminate ? 'REVIEW_REQUIRED' : (errors.length > 0 ? 'BLOCKED' : (warnings.length > 0 ? 'WARNING' : 'PASS'));
  const invcheckScore = Math.max(0, Math.min(100, 100 - errors.length * 25 - warnings.length * 5 - (indeterminate ? 35 : 0)));
  const discrepancyTotal = errors.reduce((sum, error) => sum.add(error.discrepancy ? PreciseDecimal.from(error.discrepancy).abs() : PreciseDecimal.from(0)), PreciseDecimal.from(0));
  const moneyAtRisk: Record<string, string> = (discrepancyTotal.isPositive() || indeterminate)
    ? { [inv.currency || 'UNKNOWN']: (discrepancyTotal.isPositive() ? discrepancyTotal.toFixed(decimals) : computedGrandTotal.toFixed(decimals)) }
    : {};

  const report: VerificationReport = {
    isValid: errors.length === 0,
    score: Math.round(score),
    errors,
    warnings,
    summary: {
      computedSubtotal: computedSubtotal.toFixed(decimals),
      computedTaxTotal: computedTaxTotal.toFixed(decimals),
      computedGrandTotal: computedGrandTotal.toFixed(decimals),
      extractedGrandTotal: inv.grandTotal,
      reconciled: errors.length === 0
    },
    mode: options.mode ?? 'strict',
    status: errors.length === 0 ? 'VALID' : 'INVALID',
    triage: verdict === 'PASS' ? 'AUTO_APPROVE' : 'HUMAN_ESCALATE',
    findings: [...errors, ...warnings],
    provenance: inv.provenance ?? {},
    normalizedInvoice: inv,
    verdict,
    riskVerdict,
    invcheckScore,
    moneyAtRisk,
  };
  report.auditReceipt = makeAuditReceipt(inv.raw, report.summary, [], errors.map(error => error.code));
  return report;
}

function taxBreakdownMissing(inv: NormalizedInvoice): boolean {
  return inv.taxBrackets.length === 0;
}
