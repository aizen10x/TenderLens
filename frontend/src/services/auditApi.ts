
const API_BASE_URL = 'http://127.0.0.1:8001';

export type AwardDecisionRequest = {
  decision_maker: string;
  chosen_vendor: string;
  status: 'approved' | 'overridden';
  reason: string;
};

export type AuditEvent = {
  id: number;
  decision_maker: string;
  suggested_vendor: string | null;
  chosen_vendor: string;
  status: string;
  reason: string;
  created_at: string;
};

export type AuditHistory = {
  analysis_id: string;
  total_events: number;
  events: AuditEvent[];
};

export async function saveAwardDecision(
  analysisId: string,
  decision: AwardDecisionRequest,
) {
  const response = await fetch(
    `${API_BASE_URL}/api/analyses/${analysisId}/decisions`,
    {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(decision),
    },
  );

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Unable to save award decision.');
  }

  return response.json();
}

export async function getAuditHistory(
  analysisId: string,
): Promise<AuditHistory> {
  const response = await fetch(
    `${API_BASE_URL}/api/analyses/${analysisId}/audit`,
  );

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.detail || 'Unable to load audit history.');
  }

  return response.json();
}
