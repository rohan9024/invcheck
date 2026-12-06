export const TAX_RATES: Record<string, Record<string, number[]>> = {
  DE: { standard: [19], reduced: [7], zero: [0] }, FR: { standard: [20], reduced: [5.5, 10], zero: [0] }, GB: { standard: [20], reduced: [5], zero: [0] }, CH: { standard: [8.1], reduced: [2.6], special: [3.8] }, NO: { standard: [25], reduced: [12, 15] }, IN: { standard: [18], reduced: [5, 12, 28], zero: [0] }, AU: { standard: [10], zero: [0] }, SG: { standard: [9] }, JP: { standard: [10], reduced: [8] }, CA: { standard: [5], zero: [0] },
};
const EU: Record<string, number> = { AT: 20, BE: 21, BG: 20, CY: 19, CZ: 21, DK: 25, EE: 24, EL: 24, GR: 24, ES: 21, FI: 25.5, HR: 25, HU: 27, IE: 23, IT: 22, LT: 21, LU: 17, LV: 21, MT: 18, NL: 21, PL: 23, PT: 23, RO: 21, SE: 25, SI: 22, SK: 23 };
for (const [country, rate] of Object.entries(EU)) TAX_RATES[country] = { standard: [rate], zero: [0] };
export function taxRates(country: string): Record<string, number[]> { return { ...(TAX_RATES[country.toUpperCase()] ?? {}) }; }
export function isKnownTaxRate(country: string, rate: string | number, category = 'standard'): boolean { return (taxRates(country)[category] ?? []).some(candidate => Math.abs(candidate - Number(rate)) < 1e-9); }
