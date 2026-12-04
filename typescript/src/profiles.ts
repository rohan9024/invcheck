export const PROFILES = {
  invoice: { requiresNumber: true, requiresDate: true },
  receipt: { requiresNumber: false, requiresDate: true },
  purchase_order: { requiresNumber: true, requiresDate: true },
  credit_note: { requiresNumber: true, requiresDate: true },
  expense_report: { requiresNumber: false, requiresDate: true },
  goods_receipt: { requiresNumber: false, requiresDate: true },
} as const;
export function getProfile(name: keyof typeof PROFILES) { if (!(name in PROFILES)) throw new Error(`Unknown document profile: ${name}`); return PROFILES[name]; }
