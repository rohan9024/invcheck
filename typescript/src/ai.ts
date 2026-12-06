import { InvCheckOptions, VerificationReport } from './types.js';
import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';
import { toLLMFeedback } from './middleware.js';

export async function verifyObjectResult<T extends Record<string, unknown>>(generate: () => Promise<T> | T, options: InvCheckOptions = {}): Promise<{ object: T; report: VerificationReport }> {
  const object = await generate(); const report = verifyNormalizedInvoice(normalizeInvoice(object), options);
  if (!report.isValid) throw new Error(toLLMFeedback(report));
  return { object, report };
}

export function withInvCheckRetry<T extends Record<string, unknown>>(generate: (feedback?: string) => Promise<T> | T, options: InvCheckOptions & { maxAttempts?: number } = {}) {
  return async (): Promise<{ object: T; report: VerificationReport; attempts: number }> => {
    let feedback = ''; let last: VerificationReport | undefined;
    for (let attempt = 1; attempt <= (options.maxAttempts ?? 2); attempt += 1) { const object = await generate(feedback); const report = verifyNormalizedInvoice(normalizeInvoice(object), options); last = report; if (report.isValid) return { object, report, attempts: attempt }; feedback = toLLMFeedback(report); }
    throw new Error(last ? toLLMFeedback(last) : 'invcheck retry failed');
  };
}
