import type { AnalysisResult } from '../types';
import { inr } from '../format';

const label: Record<string, string> = {
  RECOMMENDED: 'Recommended',
  RECOMMENDED_SUBJECT_TO_CLARIFICATION: 'Recommended subject to clarification',
  NOT_RECOMMENDED: 'Not recommended',
  NO_RECOMMENDATION: 'No recommendation (insufficient evidence)',
};

const roleText: Record<string, string> = {
  PRIMARY_PICK: 'Primary pick',
  COMPLIANT_ALTERNATE: 'Compliant alternate',
  FAILED_MANDATORY: 'Failed a mandatory requirement',
  NEEDS_CLARIFICATION: 'Needs clarification',
};

export default function RecommendationPage({ result }: { result: AnalysisResult }) {
  const rec = result.recommendation;
  return (
    <div className='space-y-6'>
      <p className='rounded bg-blue-50 p-3 text-sm'>
        <b>System suggestion:</b> {rec.summary} The final decision stays with you.
      </p>
      {Object.values(rec.decisions).map((d) => (
        <section key={d.vendor} className='rounded border p-4'>
          <h2 className='text-lg font-bold'>
            Vendor {d.vendor.toUpperCase()}: {label[d.recommendation] ?? d.recommendation}
          </h2>
          <p className='text-sm'>
            {roleText[d.role] ?? d.role} | Eligibility: {d.eligibility}
          </p>
          <p className='text-sm'>
            Cost scenarios: low {inr(d.leveled_low)} / base {inr(d.leveled_base)} / high {inr(d.leveled_high)}
            {d.partial ? ' (partial price)' : ''}
          </p>
          {d.flags.length > 0 && <p className='text-xs text-orange-700'>Flags: {d.flags.join(', ')}</p>}
          <ul className='mt-2 list-disc pl-5 text-sm'>
            {d.reasons.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ul>
          <div className='overflow-x-auto'>
            <table className='mt-3 w-full text-left text-xs'>
              <thead>
                <tr className='border-b'>
                  <th className='py-1'>Item</th>
                  <th>Required</th>
                  <th>Offered</th>
                  <th>Result</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {result.compliance[d.vendor].results.map((s) => (
                  <tr key={s.item_no} className='border-b'>
                    <td className='py-1'>{s.item}</td>
                    <td>{s.required}</td>
                    <td>{s.offered ?? 'not stated'}</td>
                    <td>{s.classification}</td>
                    <td>{s.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </div>
  );
}