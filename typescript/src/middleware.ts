import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';
import { InvCheckOptions, VerificationReport } from './types.js';

export function toLLMFeedback(report: VerificationReport): string {
  if (report.isValid && report.errors.length === 0) return 'The extracted financial document passed deterministic verification.';
  return [...report.errors, ...report.warnings].map(e => `${e.field}: ${e.message}`).join('\n');
}

export function validateExtraction(input: Record<string, unknown>, options?: InvCheckOptions): { report: VerificationReport; feedback: string } {
  const report = verifyNormalizedInvoice(normalizeInvoice(input), options);
  return { report, feedback: toLLMFeedback(report) };
}

export function zodMiddleware(options?: InvCheckOptions) {
  return <T extends Record<string, unknown>>(value: T): T => {
    const report = verifyNormalizedInvoice(normalizeInvoice(value), options);
    if (!report.isValid) throw new Error(toLLMFeedback(report));
    return value;
  };
}
