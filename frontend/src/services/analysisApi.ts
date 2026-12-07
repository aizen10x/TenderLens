
import type { USP1AnalysisResult } from '../types';

const API_BASE_URL = '';

export async function analyzeBids(
  boqFile: File,
  vendorFiles: File[],
  vendorNames: string[] = [],
  specificationFile?: File,
): Promise<USP1AnalysisResult> {
  const formData = new FormData();

  formData.append('boq_file', boqFile);

  vendorFiles.forEach((file) => {
    formData.append('vendor_files', file);
  });

  if (vendorNames.length > 0) {
    formData.append('vendor_names', vendorNames.join(','));
  }

  if (specificationFile) {
    formData.append('specification_file', specificationFile);
  }

  const response = await fetch(`${API_BASE_URL}/api/analyze`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Analysis failed (${response.status}): ${errorText}`);
  }

  return (await response.json()) as USP1AnalysisResult;
}

export interface WhatIfScenarioResult {
  analysis_id: string;
  scenario_type: string;
  hypothetical: boolean;
  vendor: string;
  price_reduction: number;
  original_quoted_price: number;
  simulated_quoted_price: number;
  original_primary_pick: string | null;
  simulated_primary_pick: string | null;
  recommendation_changed: boolean;
  disclaimer: string;
}

export async function simulatePriceReduction(
  analysisId: string,
  vendorName: string,
  reduction: number,
): Promise<WhatIfScenarioResult> {
  const response = await fetch(
    `${API_BASE_URL}/api/analyses/${analysisId}/what-if/price-reduction`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        vendor_name: vendorName,
        reduction,
      }),
    },
  );

  if (!response.ok) {
    const error = await response.json();
    throw new Error(
      error.detail || 'Unable to run What-If simulation.',
    );
  }

  return (await response.json()) as WhatIfScenarioResult;
}
