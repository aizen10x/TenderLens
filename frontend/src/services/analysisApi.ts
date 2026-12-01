
import type { USP1AnalysisResult } from '../types';

const API_BASE_URL = 'http://127.0.0.1:8001';

export async function analyzeBids(
  boqFile: File,
  vendorFiles: File[],
  vendorNames: string[] = [],
): Promise<USP1AnalysisResult> {
  const formData = new FormData();

  formData.append('boq_file', boqFile);

  vendorFiles.forEach((file) => {
    formData.append('vendor_files', file);
  });

  vendorNames.forEach((name) => {
    formData.append('vendor_names', name);
  });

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
