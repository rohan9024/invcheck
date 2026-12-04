export type RoundingMode = 'HALF_UP' | 'HALF_EVEN';

export interface InvCheckOptions {
  tolerance?: number | string;   // Default 0.01 (cents)
  roundingMode?: RoundingMode;   // Default 'HALF_UP' (or 'HALF_EVEN' for EN 16931)
  strictIdentifiers?: boolean;   // Default true
  currency?: string;
  profile?: string;
  compliance?: string;
}

export type DecimalInput = number | string;

export interface NormalizedLineItem {
  id?: string;
  description?: string;
  quantity: DecimalInput;
  unitPrice: DecimalInput;
  lineTotal: DecimalInput;
  discountRate?: DecimalInput;   // e.g. 10 for 10%
  discountAmount?: DecimalInput;
  taxRate?: DecimalInput;        // e.g. 19 for 19%
  taxAmount?: DecimalInput;
  raw: Record<string, unknown>;
}

export interface NormalizedTaxBracket {
  rate: DecimalInput;            // e.g. 19 for 19%
  basis: DecimalInput;           // taxable base amount
  amount: DecimalInput;          // tax collected
}

export interface NormalizedInvoice {
  invoiceId?: string;
  invoiceDate?: string;
  supplierName?: string;
  currency?: string;
  subtotal?: DecimalInput;
  taxTotal?: DecimalInput;
  grandTotal?: DecimalInput;
  shippingAmount?: DecimalInput;
  discountAmount?: DecimalInput;
  amountPaid?: DecimalInput;
  amountDue?: DecimalInput;
  withholdingTax?: DecimalInput;
  retentionAmount?: DecimalInput;
  taxInclusive?: boolean | 'auto';
  items: NormalizedLineItem[];
  taxBrackets: NormalizedTaxBracket[];
  identifiers: {
    iban?: string;
    vatId?: string;
    ein?: string;
    abn?: string;
  };
  raw: Record<string, unknown>;
}

export type ErrorSeverity = 'ERROR' | 'WARNING';

export interface ValidationError {
  code: string;
  field: string;
  severity: ErrorSeverity;
  message: string;
  expected?: string;
  actual?: string;
  discrepancy?: string;
}

export interface VerificationReport {
  isValid: boolean;
  score: number;                 // 0 to 100 confidence score
  errors: ValidationError[];
  warnings: ValidationError[];
  summary: {
    computedSubtotal: string;
    computedTaxTotal: string;
    computedGrandTotal: string;
    extractedGrandTotal?: DecimalInput;
    reconciled: boolean;
  };
}

export interface FieldChange {
  field: string;
  oldValue: unknown;
  newValue: unknown;
  reason: string;
  confidence: number;            // 0.00 to 1.00
}

export interface RepairResult {
  repaired: Record<string, unknown>;
  normalized: NormalizedInvoice;
  changes: FieldChange[];
  wasRepaired: boolean;
}
