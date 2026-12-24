import { InvCheckOptions, NormalizedInvoice, RepairResult, VerificationReport } from './types.js';
import { normalizeInvoice, isNormalizedInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';
import { repairInvoice } from './repair.js';

export * from './types.js';
export * from './decimal.js';
export * from './checksums.js';
export * from './normalizer.js';
export * from './arithmetic.js';
export * from './repair.js';
export * from './mcp.js';
export * from './adapters.js';
export * from './middleware.js';
export * from './currency.js';
export * from './xml.js';
export * from './reconciliation.js';
export * from './patches.js';
export * from './profiles.js';
export * from './audit.js';
export * from './ids.js';
export * from './tax.js';
export * from './en16931.js';
export * from './ingestion.js';
export * from './zod.js';
export * from './ai.js';
export * from './match.js';
export * from './benchmark.js';
export * from './html.js';
export * from './accounting.js';
export * from './fuzz.js';
export * from './forensics.js';
export * from './telemetry.js';
export * from './skill.js';
export * from './doctor.js';
export * from './evidenceGraph.js';
export * from './verifier.js';

/**
 * Primary One-Liner Verifier API.
 */
export function verifyInvoice(
  input: Record<string, unknown> | NormalizedInvoice,
  options?: InvCheckOptions
): VerificationReport {
  const normalized = isNormalizedInvoice(input)
    ? input
    : normalizeInvoice(input as Record<string, unknown>);

  return verifyNormalizedInvoice(normalized, options);
}
