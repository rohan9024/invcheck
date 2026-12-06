import { InvCheckOptions } from './types.js';
import { normalizeInvoice } from './normalizer.js';
import { verifyNormalizedInvoice } from './arithmetic.js';

type Refinable = { superRefine?: (fn: (value: unknown, ctx: { addIssue: (issue: unknown) => void }) => void) => unknown };

export function withInvCheck<T extends Refinable>(schema: T, options: InvCheckOptions = {}): T {
  if (typeof schema.superRefine !== 'function') throw new TypeError('withInvCheck expects a Zod-like schema with superRefine()');
  const original = schema.superRefine.bind(schema);
  original((value: unknown, ctx: { addIssue: (issue: unknown) => void }) => {
    const report = verifyNormalizedInvoice(normalizeInvoice(value as Record<string, unknown>), options);
    for (const issue of [...report.errors, ...report.warnings]) ctx.addIssue({ code: 'custom', path: issue.field.split('.'), message: issue.message });
  });
  return schema;
}

export function invcheckSchema<T extends Refinable>(schema: T, options: InvCheckOptions = {}): T { return withInvCheck(schema, options); }
