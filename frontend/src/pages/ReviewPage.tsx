import { useState } from 'react';
import type { AnalysisResult } from '../types';

type AuditEntry = {
  time: string;
  action: string;
  suggested: string;
  chosen: string;
  status: string;
  reason: string;
};

function draftQuestions(result: AnalysisResult): Record<string, string[]> {
  const out: Record<string, string[]> = {};
  for (const v of Object.keys(result.leveled)) {
    const qs: string[] = [];
    for (const a of result.leveled[v].adjustments) {
      qs.push(
        `Item '${a.item}': ${a.reason}. Please confirm whether it is included in your price, and the price if not.`,
      );
    }
    for (const s of result.compliance[v].results) {
      if (s.classification !== 'COMPLIANT') {
        qs.push(
          `Item '${s.item}': required ${s.required}, offered ${s.offered ?? 'not stated'}. Please confirm the exact specification you are offering.`,
        );
      }
    }
    out[v] = qs;
  }
  return out;
}

export default function ReviewPage({ result }: { result: AnalysisResult }) {
  const decisions = Object.values(result.recommendation.decisions);
  const suggested = decisions.find((d) => d.role === 'PRIMARY_PICK')?.vendor ?? '';
  const drafts = draftQuestions(result);
  const [chosen, setChosen] = useState(suggested || decisions[0]?.vendor || '');
  const [name, setName] = useState('');
  const [reason, setReason] = useState('');
  const [message, setMessage] = useState('');
  const [audit, setAudit] = useState<AuditEntry[]>([]);

  function decide(kind: 'approved' | 'overridden') {
    if (!name.trim()) {
      setMessage('Your name is required');
      return;
    }
    if (kind === 'approved' && chosen !== suggested) {
      setMessage('Approve is only for the suggested vendor. Use override instead.');
      return;
    }
    if (kind === 'overridden' && !reason.trim()) {
      setMessage('A reason is required to override');
      return;
    }
    const entry: AuditEntry = {
      time: new Date().toLocaleString('en-IN'),
      action: 'award_decision by ' + name.trim(),
      suggested: suggested || 'none',
      chosen,
      status: kind,
      reason: reason.trim(),
    };
    setAudit([entry, ...audit]);
    setMessage('Saved: ' + kind + ' (vendor ' + chosen.toUpperCase() + ')');
  }

  return (
    <div className='space-y-8'>
      <section className='rounded border p-4'>
        <h2 className='text-lg font-bold'>Clarification drafts (review before sending)</h2>
        <p className='text-xs text-gray-600'>
          These are drafts only. Nothing is sent automatically. Copy, edit and send them yourself.
        </p>
        {Object.entries(drafts).map(([v, qs]) => (
          <div key={v} className='mt-3'>
            <h3 className='font-semibold'>Vendor {v.toUpperCase()}</h3>
            {qs.length === 0 ? (
              <p className='text-sm'>No open questions.</p>
            ) : (
              <textarea
                className='h-32 w-full rounded border p-2 text-sm'
                defaultValue={qs.map((q, i) => i + 1 + '. ' + q).join('\n')}
              />
            )}
          </div>
        ))}
      </section>

      <section className='rounded border p-4'>
        <h2 className='text-lg font-bold'>Your decision</h2>
        <p className='text-sm'>
          System suggestion: {suggested ? 'Vendor ' + suggested.toUpperCase() : 'no vendor can be recommended yet'}
        </p>
        <div className='mt-3 space-y-2 text-sm'>
          <select className='rounded border p-1' value={chosen} onChange={(e) => setChosen(e.target.value)}>
            {decisions.map((d) => (
              <option key={d.vendor} value={d.vendor}>
                Vendor {d.vendor.toUpperCase()}
              </option>
            ))}
          </select>
          <input
            className='block w-full rounded border p-2'
            placeholder='Your name'
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <textarea
            className='block w-full rounded border p-2'
            placeholder='Reason (required if you override)'
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          <div className='flex flex-wrap gap-3'>
            <button onClick={() => decide('approved')} className='rounded bg-green-700 px-4 py-2 text-white'>
              Approve suggestion
            </button>
            <button onClick={() => decide('overridden')} className='rounded bg-orange-600 px-4 py-2 text-white'>
              Override
            </button>
            <button disabled className='rounded bg-gray-300 px-4 py-2 text-gray-600'>
              Download PDF (connects with backend)
            </button>
          </div>
          {message && <p className='text-sm'>{message}</p>}
        </div>
      </section>

      <section className='rounded border p-4'>
        <h2 className='text-lg font-bold'>Audit history</h2>
        {audit.length === 0 ? (
          <p className='text-sm'>No decisions recorded yet.</p>
        ) : (
          <table className='mt-2 w-full text-left text-xs'>
            <thead>
              <tr className='border-b'>
                <th className='py-1'>Time</th>
                <th>Action</th>
                <th>Suggested</th>
                <th>Chosen</th>
                <th>Status</th>
                <th>Reason</th>
              </tr>
            </thead>
            <tbody>
              {audit.map((a, i) => (
                <tr key={i} className='border-b'>
                  <td className='py-1'>{a.time}</td>
                  <td>{a.action}</td>
                  <td>{a.suggested}</td>
                  <td>{a.chosen}</td>
                  <td>{a.status}</td>
                  <td>{a.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}