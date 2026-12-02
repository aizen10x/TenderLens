
import { useCallback, useEffect, useState } from 'react';
import type { USP1AnalysisResult } from '../types';
import { inr } from '../format';

type AuditEntry = {
  id: number;
  decision_id: number;
  action: string;
  suggested_vendor: string | null;
  previous_vendor: string | null;
  new_vendor: string;
  decision_maker: string;
  reason: string | null;
  created_at: string;
};

type ApprovalHistory = {
  analysis_id: string;
  decision_count: number;
  decisions: Array<{
    id: number;
    suggested_vendor: string | null;
    chosen_vendor: string;
    decision_status: string;
    decision_maker: string;
    reason: string | null;
    created_at: string;
  }>;
  audit_count: number;
  audit_history: AuditEntry[];
};

export default function ReviewPage({
  result,
}: {
  result: USP1AnalysisResult;
}) {
  const rec = result.recommendation;
  const fix = result.fix_to_win;

  const suggested = rec.primary_pick?.vendor ?? '';
  const vendors = Object.keys(result.vendors);

  const [chosen, setChosen] = useState(
    suggested || vendors[0] || '',
  );
  const [name, setName] = useState('');
  const [reason, setReason] = useState('');
  const [message, setMessage] = useState('');
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [saving, setSaving] = useState(false);

  const clarificationDrafts = Object.entries(fix.vendors)
    .filter(([, vendor]) => vendor.clarification_draft);

  const loadAuditHistory = useCallback(async () => {
    if (!result.analysis_id) {
      setAudit([]);
      setLoadingHistory(false);
      setMessage('Analysis ID is missing. Please run the analysis again.');
      return;
    }

    setLoadingHistory(true);

    try {
      const response = await fetch(
        `/api/approvals/${encodeURIComponent(result.analysis_id)}`,
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || 'Could not load approval history.',
        );
      }

      const history = data as ApprovalHistory;
      setAudit(history.audit_history || []);
    } catch (error) {
      setAudit([]);
      setMessage(
        error instanceof Error
          ? error.message
          : 'Could not load approval history.',
      );
    } finally {
      setLoadingHistory(false);
    }
  }, [result.analysis_id]);

  useEffect(() => {
    setChosen(suggested || vendors[0] || '');
    setName('');
    setReason('');
    setMessage('');
    setAudit([]);

    void loadAuditHistory();
  }, [result.analysis_id, loadAuditHistory]);

  async function decide(kind: 'approved' | 'overridden') {
    if (!name.trim()) {
      setMessage('Your name is required.');
      return;
    }

    if (!chosen) {
      setMessage('Please select a vendor.');
      return;
    }

    if (kind === 'approved' && !suggested) {
      setMessage('There is no system recommendation to approve.');
      return;
    }

    if (kind === 'approved' && chosen !== suggested) {
      setMessage(
        'Approve is only for the suggested vendor. Use Override instead.',
      );
      return;
    }

    if (kind === 'overridden' && !reason.trim()) {
      setMessage('A reason is required to override.');
      return;
    }

    if (!result.analysis_id) {
      setMessage('Analysis ID is missing. Please run the analysis again.');
      return;
    }

    setSaving(true);
    setMessage('');

    try {
      const response = await fetch('/api/approvals', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          analysis_id: result.analysis_id,
          suggested_vendor: suggested || null,
          chosen_vendor: chosen,
          decision_status: kind === 'approved' ? 'APPROVED' : 'OVERRIDDEN',
          decision_maker: name.trim(),
          reason: reason.trim() || null,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || 'Could not save the award decision.',
        );
      }

      setMessage(
        `Successfully saved ${kind} decision for ${chosen}.`,
      );

      await loadAuditHistory();
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : 'Could not save the award decision.',
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold">Review and Approve</h1>
        <p className="mt-1 text-sm text-gray-500">
          Review the system recommendation, evidence and clarification
          requirements before making the final award decision.
        </p>
      </header>

      <section className="rounded-lg border bg-blue-50 p-4">
        <h2 className="font-bold">System recommendation</h2>

        <p className="mt-2 text-sm">
          Status: {rec.recommendation_status}
        </p>

        {rec.primary_pick ? (
          <>
            <p className="mt-2 text-lg font-bold">
              {rec.primary_pick.vendor}
            </p>
            <p className="text-sm">
              Recommended leveled base price:{' '}
              <strong>
                {inr(rec.primary_pick.leveled_base)}
              </strong>
            </p>
            <p className="mt-2 text-sm text-gray-700">
              {rec.primary_pick.reason}
            </p>
          </>
        ) : (
          <p className="mt-2 text-sm text-orange-800">
            No primary vendor has been recommended.
          </p>
        )}
      </section>

      <section className="rounded-lg border p-4">
        <h2 className="text-lg font-bold">Pre-award evidence checklist</h2>

        <div className="mt-3 space-y-3 text-sm">
          <div className="flex justify-between gap-3">
            <span>Vendors analyzed</span>
            <strong>{result.vendor_count}</strong>
          </div>

          <div className="flex justify-between gap-3">
            <span>Primary recommendation available</span>
            <strong>{suggested ? 'Yes' : 'No'}</strong>
          </div>

          <div className="flex justify-between gap-3">
            <span>Compliant alternates</span>
            <strong>{rec.alternates.length}</strong>
          </div>

          <div className="flex justify-between gap-3">
            <span>Not recommended vendors</span>
            <strong>{rec.not_recommended.length}</strong>
          </div>

          <div className="flex justify-between gap-3">
            <span>Vendors requiring clarification</span>
            <strong>{rec.insufficient_information.length}</strong>
          </div>

          <div className="flex justify-between gap-3">
            <span>Close-call warning</span>
            <strong>{rec.close_call ? 'Yes' : 'No'}</strong>
          </div>
        </div>

        <p className="mt-3 rounded bg-yellow-50 p-3 text-xs text-yellow-900">
          This checklist summarizes the available analysis. It does not
          replace manual verification of tender documents and vendor
          commitments.
        </p>
      </section>

      <section className="rounded-lg border p-4">
        <h2 className="text-lg font-bold">
          Clarification drafts
        </h2>

        <p className="mt-1 text-xs text-gray-500">
          Review, edit and send these messages yourself. Nothing is
          automatically sent to vendors.
        </p>

        {clarificationDrafts.length === 0 ? (
          <p className="mt-3 text-sm">
            No clarification drafts are available.
          </p>
        ) : (
          clarificationDrafts.map(([vendor, data]) => (
            <div key={vendor} className="mt-4">
              <h3 className="mb-2 font-semibold">
                {vendor}
              </h3>

              <textarea
                className="min-h-32 w-full rounded-lg border p-3 text-sm"
                defaultValue={data.clarification_draft ?? ''}
              />
            </div>
          ))
        )}
      </section>

      <section className="rounded-lg border p-4">
        <h2 className="text-lg font-bold">Final award decision</h2>

        <p className="mt-1 text-sm text-gray-500">
          Select the vendor and record your decision.
        </p>

        <div className="mt-4 space-y-3">
          <label className="block text-sm font-medium">
            Select vendor
          </label>

          <select
            className="w-full rounded-lg border p-2 text-sm"
            value={chosen}
            onChange={(event) => {
              setChosen(event.target.value);
              setMessage('');
            }}
            disabled={saving || vendors.length === 0}
          >
            {vendors.map((vendor) => (
              <option key={vendor} value={vendor}>
                {vendor}
              </option>
            ))}
          </select>

          <input
            className="w-full rounded-lg border p-2 text-sm"
            placeholder="Your name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            disabled={saving}
          />

          <textarea
            className="w-full rounded-lg border p-2 text-sm"
            placeholder="Reason (mandatory if you override)"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
            disabled={saving}
          />

          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => void decide('approved')}
              disabled={!suggested || saving}
              className="rounded-lg bg-green-700 px-4 py-2 text-sm text-white disabled:opacity-40"
            >
              {saving ? 'Saving...' : 'Approve suggestion'}
            </button>

            <button
              onClick={() => void decide('overridden')}
              disabled={saving || vendors.length === 0}
              className="rounded-lg bg-orange-600 px-4 py-2 text-sm text-white disabled:opacity-40"
            >
              {saving ? 'Saving...' : 'Override recommendation'}
            </button>
          </div>

          {message && (
            <p className="rounded bg-gray-100 p-3 text-sm">
              {message}
            </p>
          )}
        </div>
      </section>

      <section className="rounded-lg border p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-bold">Audit history</h2>

          <button
            type="button"
            onClick={() => void loadAuditHistory()}
            disabled={loadingHistory}
            className="rounded border px-3 py-1.5 text-xs disabled:opacity-40"
          >
            {loadingHistory ? 'Refreshing...' : 'Refresh history'}
          </button>
        </div>

        {loadingHistory ? (
          <p className="mt-3 text-sm text-gray-500">
            Loading saved decisions...
          </p>
        ) : audit.length === 0 ? (
          <p className="mt-2 text-sm text-gray-500">
            No decisions recorded for this analysis yet.
          </p>
        ) : (
          <div className="mt-3 space-y-3">
            {audit.map((entry) => (
              <div
                key={entry.id}
                className="rounded-lg border bg-gray-50 p-3 text-sm"
              >
                <p className="font-semibold">
                  {entry.action}
                </p>

                <p>
                  Time: {new Date(entry.created_at).toLocaleString('en-IN')}
                </p>

                <p>Decision maker: {entry.decision_maker}</p>

                <p>
                  Suggested: {entry.suggested_vendor || 'No recommendation'}
                </p>

                <p>
                  Previous vendor: {entry.previous_vendor || 'None'}
                </p>

                <p>Chosen: {entry.new_vendor}</p>

                <p>Reason: {entry.reason || 'Not provided'}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      <p className="rounded-lg border bg-green-50 p-3 text-xs text-green-900">
        Decisions and audit history are saved to the TenderLens backend
        database. They remain associated with this analysis and can be
        retrieved after refreshing the page. Final award responsibility
        remains with the authorized decision maker.
      </p>
    </div>
  );
}
