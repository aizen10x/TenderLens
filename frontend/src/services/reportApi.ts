export async function downloadComparativeReport(
  analysisId: string,
): Promise<void> {
  if (!analysisId) {
    throw new Error('Analysis ID is missing.');
  }

  const response = await fetch(
    `/api/analyses/${encodeURIComponent(analysisId)}/report.pdf`,
  );

  if (!response.ok) {
    let message = 'Could not download the comparative report.';

    try {
      const data = await response.json();
      message = data.detail || message;
    } catch {
      // Keep the default error message.
    }

    throw new Error(`${message} (HTTP ${response.status})`);
  }

  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement('a');

  link.href = url;
  link.download = `TenderLens_Comparative_Report_${analysisId.slice(0, 8)}.pdf`;

  document.body.appendChild(link);
  link.click();
  link.remove();

  window.setTimeout(() => {
    window.URL.revokeObjectURL(url);
  }, 1000);
}
