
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

export type USP1ScopeItem = {
  item: string;
  status: string;
  source_file: string;
  source_row: number;
  issue: string | null;
  boq_quantity?: number;
  vendor_quantity?: number;
  unit?: string;
};

export type USP1Adjustment = {
  description: string;
  low: number | null;
  base: number | null;
  high: number | null;
  source: string;
  status: string;
};

export type USP1LeveledPrice = {
  quoted_price: number;
  leveled_low: number;
  leveled_base: number;
  leveled_high: number;
  is_partial: boolean;
  price_status: string;
  adjustments: USP1Adjustment[];
  unresolved_items: string[];
  estimated_items: string[];
};

export type USP1VendorResult = {
  quoted_total: number;
  scope_analysis: {
    total_boq_items: number;
    total_analyzed_items: number;
    items: USP1ScopeItem[];
  };
  validation_errors: string[];
  leveled_price: USP1LeveledPrice;
};

// ==========================================
// SUPPORTING FEATURE 2: BID SIMILARITY DETECTOR
// ==========================================

export type BidSimilarityIndicator = {
  type: string;
  description: string;
  evidence_count: number;
};

export type SimilarPriceMatch = {
  item: string;
  vendor_a_rate: number;
  vendor_b_rate: number;
  difference_percent: number;
};

export type BidVendorPairComparison = {
  vendor_a: string;
  vendor_b: string;
  common_items_count: number;
  average_price_difference_percent: number | null;
  item_order_similarity_percent: number;
  similar_price_matches: SimilarPriceMatch[];
  indicators: BidSimilarityIndicator[];
  suspicious_pattern_found: boolean;
};

export type BidSimilarityAnalysis = {
  feature_name: string;
  vendors_analyzed: number;
  vendor_pairs_compared: number;
  flagged_pairs_count: number;
  flagged_pairs: BidVendorPairComparison[];
  all_comparisons: BidVendorPairComparison[];
  disclaimer: string;
};

// ==========================================
// COMPLETE TENDERLENS USP1 + FEATURE 2 RESULT
// ==========================================

export type USP1AnalysisResult = {
  boq_file: string;
  vendor_count: number;
  vendors: Record<string, USP1VendorResult>;

  // Supporting Feature 2
  bid_similarity_analysis: BidSimilarityAnalysis;
};
