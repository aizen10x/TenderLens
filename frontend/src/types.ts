export type ScopeRow = {
  item_no: number;
  item: string;
  status: string;
  boq_quantity: number;
  boq_unit: string;
  vendor_quantity: number | null;
  vendor_unit: string | null;
  vendor_rate: number | null;
  line_total: number | null;
  flag: string;
  note: string;
  source: string;
  offered_spec: string | null;
};

export type Adjustment = {
  item_no: number;
  item: string;
  reason: string;
  low: number | null;
  base: number | null;
  high: number | null;
  label: string;
  note: string;
};

export type Leveled = {
  vendor: string;
  quoted_total: number;
  adjustments: Adjustment[];
  leveled_low: number;
  leveled_base: number;
  leveled_high: number;
  partial: boolean;
  unresolved: string[];
};

export type SpecResult = {
  item_no: number;
  item: string;
  mandatory: boolean;
  required: string;
  offered: string | null;
  classification: string;
  reason: string;
  source: string;
};

export type Compliance = {
  vendor: string;
  results: SpecResult[];
  eligibility: string;
  failures: string[];
  open_issues: string[];
  compliant_percent: number;
};

export type Decision = {
  vendor: string;
  eligibility: string;
  recommendation: string;
  role: string;
  leveled_low: number;
  leveled_base: number;
  leveled_high: number;
  partial: boolean;
  flags: string[];
  reasons: string[];
  unresolved: string[];
};

export type AnalysisResult = {
  analysis_id: string;
  rows: Record<string, ScopeRow[]>;
  leveled: Record<string, Leveled>;
  compliance: Record<string, Compliance>;
  recommendation: { decisions: Record<string, Decision>; summary: string };
};