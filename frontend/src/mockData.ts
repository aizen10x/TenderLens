import type { AnalysisResult, Compliance, Leveled, ScopeRow, SpecResult } from './types';

function mk(
  file: string, itemNo: number, item: string, status: string,
  boqQty: number, boqUnit: string,
  rate: number | null, total: number | null, spec: string | null,
): ScopeRow {
  const excluded = status === 'EXPLICITLY_EXCLUDED';
  return {
    item_no: itemNo,
    item,
    status,
    boq_quantity: boqQty,
    boq_unit: boqUnit,
    vendor_quantity: excluded ? null : boqQty,
    vendor_unit: excluded ? null : boqUnit,
    vendor_rate: rate,
    line_total: total,
    flag: 'OK',
    note: '',
    source: `${file} row ${itemNo + 1}`,
    offered_spec: spec,
  };
}

function spec(
  file: string, itemNo: number, item: string, required: string,
  offered: string | null, classification: string, reason: string,
): SpecResult {
  return {
    item_no: itemNo, item, mandatory: true, required, offered,
    classification, reason, source: `${file} row ${itemNo + 1}`,
  };
}

const rowsA: ScopeRow[] = [
  mk('vendor_a.csv', 1, 'Cement', 'INCLUDED', 200, 'BAG', 380, 76000, 'OPC 53 grade'),
  mk('vendor_a.csv', 2, 'TMT Steel', 'INCLUDED', 10000, 'KG', 65, 650000, 'Fe500D'),
  mk('vendor_a.csv', 3, 'Sand', 'INCLUDED', 100, 'TON', 1200, 120000, null),
  mk('vendor_a.csv', 4, 'Scaffolding', 'INCLUDED', 1, 'LOT', 80000, 80000, null),
  mk('vendor_a.csv', 5, 'Ready Mix Concrete', 'INCLUDED', 50, 'CUM', 5500, 275000, 'M25'),
];

const rowsB: ScopeRow[] = [
  mk('vendor_b.csv', 1, 'Cement', 'INCLUDED', 200, 'BAG', 370, 74000, 'OPC 53 grade'),
  mk('vendor_b.csv', 2, 'TMT Steel', 'INCLUDED', 10000, 'KG', 62, 620000, null),
  mk('vendor_b.csv', 3, 'Sand', 'INCLUDED', 100, 'TON', 1150, 115000, null),
  mk('vendor_b.csv', 4, 'Scaffolding', 'EXPLICITLY_EXCLUDED', 1, 'LOT', null, null, null),
  mk('vendor_b.csv', 5, 'Ready Mix Concrete', 'INCLUDED', 50, 'CUM', 5000, 250000, 'M20'),
];

const rowsC: ScopeRow[] = [
  mk('vendor_c.csv', 1, 'Cement', 'INCLUDED', 200, 'BAG', 385, 77000, 'OPC 53 grade'),
  mk('vendor_c.csv', 2, 'TMT Steel', 'INCLUDED', 10000, 'KG', 64, 640000, 'Fe500D'),
  mk('vendor_c.csv', 3, 'Sand', 'INCLUDED', 100, 'TON', 1180, 118000, null),
  mk('vendor_c.csv', 4, 'Scaffolding', 'INCLUDED', 1, 'LOT', 85000, 85000, null),
  mk('vendor_c.csv', 5, 'Ready Mix Concrete', 'INCLUDED', 50, 'CUM', 5600, 280000, 'M25'),
];

function levelOk(vendor: string, total: number): Leveled {
  return {
    vendor, quoted_total: total, adjustments: [],
    leveled_low: total, leveled_base: total, leveled_high: total,
    partial: false, unresolved: [],
  };
}

function compOk(vendor: string, file: string): Compliance {
  return {
    vendor,
    results: [
      spec(file, 1, 'Cement', 'OPC 53 grade', 'OPC 53 grade', 'COMPLIANT', 'Cement OPC 53 matches'),
      spec(file, 2, 'TMT Steel', 'Fe500D', 'Fe500D', 'COMPLIANT', 'Steel grade Fe500D matches'),
      spec(file, 5, 'Ready Mix Concrete', 'M25', 'M25', 'COMPLIANT', 'Concrete grade M25 matches'),
    ],
    eligibility: 'COMPLIANT', failures: [], open_issues: [], compliant_percent: 100,
  };
}

export const mockResult: AnalysisResult = {
  analysis_id: 'mock',
  rows: { a: rowsA, b: rowsB, c: rowsC },
  leveled: {
    a: levelOk('a', 1201000),
    b: {
      vendor: 'b',
      quoted_total: 1059000,
      adjustments: [
        {
          item_no: 4, item: 'Scaffolding', reason: 'Explicitly excluded',
          low: 80000, base: 82500, high: 85000,
          label: 'Estimated from other vendors', note: 'Based on 2 other vendor price(s)',
        },
      ],
      leveled_low: 1139000, leveled_base: 1141500, leveled_high: 1144000,
      partial: true, unresolved: [],
    },
    c: levelOk('c', 1200000),
  },
  compliance: {
    a: compOk('a', 'vendor_a.csv'),
    b: {
      vendor: 'b',
      results: [
        spec('vendor_b.csv', 1, 'Cement', 'OPC 53 grade', 'OPC 53 grade', 'COMPLIANT', 'Cement OPC 53 matches'),
        spec('vendor_b.csv', 2, 'TMT Steel', 'Fe500D', null, 'MISSING_INFORMATION', 'Vendor did not state a specification'),
        spec('vendor_b.csv', 5, 'Ready Mix Concrete', 'M25', 'M20', 'DOWNGRADE', 'Offered M20 is lower than required M25'),
      ],
      eligibility: 'NON_COMPLIANT_MANDATORY',
      failures: ['Ready Mix Concrete: Offered M20 is lower than required M25'],
      open_issues: ['TMT Steel: Vendor did not state a specification'],
      compliant_percent: 33.3,
    },
    c: compOk('c', 'vendor_c.csv'),
  },
  recommendation: {
    summary: 'C is the best-supported choice (leveled base 1,200,000). Final decision stays with the user.',
    decisions: {
      a: {
        vendor: 'a', eligibility: 'COMPLIANT', recommendation: 'NOT_RECOMMENDED',
        role: 'COMPLIANT_ALTERNATE',
        leveled_low: 1201000, leveled_base: 1201000, leveled_high: 1201000,
        partial: false, flags: [],
        reasons: ['Compliant, but 1,000 (0.08%) higher than C'], unresolved: [],
      },
      b: {
        vendor: 'b', eligibility: 'NON_COMPLIANT_MANDATORY', recommendation: 'NOT_RECOMMENDED',
        role: 'FAILED_MANDATORY',
        leveled_low: 1139000, leveled_base: 1141500, leveled_high: 1144000,
        partial: true, flags: ['PARTIAL_PRICE'],
        reasons: [
          'Ready Mix Concrete: Offered M20 is lower than required M25',
          'TMT Steel: Vendor did not state a specification',
        ],
        unresolved: [],
      },
      c: {
        vendor: 'c', eligibility: 'COMPLIANT', recommendation: 'RECOMMENDED',
        role: 'PRIMARY_PICK',
        leveled_low: 1200000, leveled_base: 1200000, leveled_high: 1200000,
        partial: false, flags: ['CLOSE_CALL'], reasons: [], unresolved: [],
      },
    },
  },
};