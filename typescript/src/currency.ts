const MINOR_UNITS: Record<string, number> = { BHD: 3, KWD: 3, JOD: 3, OMR: 3, TND: 3, JPY: 0, KRW: 0, CLP: 0, VND: 0 };
export function currencyMinorUnits(currency?: string): number { return MINOR_UNITS[(currency ?? 'USD').toUpperCase()] ?? 2; }
