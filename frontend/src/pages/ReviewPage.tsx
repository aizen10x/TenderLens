
import { useState } from 'react';
import type { USP1AnalysisResult } from '../types';
import { inr } from '../format';

type AuditEntry = {
  time: string;
  action: string;
  suggested: string;
  chosen: string;
  status: string;
  reason: string;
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

  const clarificationDrafts = Object.entries(fix.vendors)
    .filter(([, vendor]) => vendor.clarification_draft);

  function decide(kind: 'approved' | 'overridden') {
    if (!name.trim()) {
      setMessage('Your name is required.');
      return;
    }

    if (!chosen) {
      setMessage('Please select a vendor.');
      return;
    }

    if (kind === 'approved' && chosen !== suggested) {
      setMessage(
        'Approve is only for the suggested vendor. Use Override instead.',
      );
      return;
    }

    if (kind === 'approved' && !suggested) {
      setMessage('There is no system recommendation to approve.');
      return;
    }

    if (kind === 'overridden' && !reason.trim()) {
      setMessage('A reason is required to override.');
      return;
    }

    const entry: AuditEntry = {
      time: new Date().toLocaleString('en-IN'),
      action: `Award decision by ${name.trim()}`,
      suggested: suggested || 'No recommendation',
      chosen,
      status: kind,
      reason: reason.trim(),
    };

    setAudit((previous) => [entry, ...previous]);
    setMessage(
      `Saved locally: ${kind} — Vendor ${chosen.toUpperCase()}`,
    );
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
            <span>Vendor quotations analyzed</span>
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
          />

          <textarea
            className="w-full rounded-lg border p-2 text-sm"
            placeholder="Reason (mandatory if you override)"
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />

          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => decide('approved')}
              disabled={!suggested}
              className="rounded-lg bg-green-700 px-4 py-2 text-sm text-white disabled:opacity-40"
            >
              Approve suggestion
            </button>

            <button
              onClick={() => decide('overridden')}
              className="rounded-lg bg-orange-600 px-4 py-2 text-sm text-white"
            >
              Override recommendation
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
        <h2 className="text-lg font-bold">Audit history</h2>

        {audit.length === 0 ? (
          <p className="mt-2 text-sm text-gray-500">
            No decisions recorded in this session yet.
          </p>
        ) : (
          <div className="mt-3 space-y-3">
            {audit.map((entry, index) => (
              <div
                key={`${entry.time}-${index}`}
                className="rounded-lg border bg-gray-50 p-3 text-sm"
              >
                <p className="font-semibold">
                  {entry.status.toUpperCase()}
                </p>
                <p>Time: {entry.time}</p>
                <p>Decision maker: {entry.action}</p>
                <p>Suggested: {entry.suggested}</p>
                <p>Chosen: {entry.chosen}</p>
                <p>Reason: {entry.reason || 'Not provided'}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      <p className="rounded-lg border bg-yellow-50 p-3 text-xs text-yellow-900">
        Important: Decisions and audit history are currently stored only
        in frontend session state. They are not permanently saved to
        the backend database. Do not treat this as a finalized,
        persistent approval record.
      </p>
    </div>
  );
}
