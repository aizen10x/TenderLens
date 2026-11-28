import type { AnalysisResult } from '../types';
import { inr } from '../format';

const badge: Record<string, string> = {
  INCLUDED: 'bg-green-100 text-green-800',
  EXPLICITLY_EXCLUDED: 'bg-red-100 text-red-800',
  NOT_MENTIONED: 'bg-yellow-100 text-yellow-800',
  PARTIALLY_INCLUDED: 'bg-orange-100 text-orange-800',
  AMBIGUOUS_MAPPING: 'bg-purple-100 text-purple-800',
};

export default function ComparisonPage({ result }: { result: AnalysisResult }) {
  return (
    <div className='space-y-8'>
      {Object.keys(result.rows).map((v) => {
        const lv = result.leveled[v];
        return (
          <section key={v} className='rounded border p-4'>
            <h2 className='text-lg font-bold'>Vendor {v.toUpperCase()}</h2>
            <div className='overflow-x-auto'>
              <table className='mt-2 w-full text-left text-sm'>
                <thead>
                  <tr className='border-b'>
                    <th className='py-1'>Item</th>
                    <th>Status</th>
                    <th>Quantity</th>
                    <th>Total</th>
                    <th>Note</th>
                  </tr>
                </thead>
                <tbody>
                  {result.rows[v].map((r) => (
                    <tr key={r.item_no} className='border-b'>
                      <td className='py-1'>{r.item}</td>
                      <td>
                        <span className={`rounded px-2 py-0.5 text-xs ${badge[r.status] ?? 'bg-gray-100'}`}>
                          {r.status}
                        </span>
                      </td>
                      <td>
                        {r.vendor_quantity ?? '-'} {r.vendor_unit ?? ''}
                      </td>
                      <td>{inr(r.line_total)}</td>
                      <td className='text-xs text-gray-600'>
                        {r.flag !== 'OK' ? r.flag + ': ' : ''}
                        {r.note}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className='mt-3 rounded bg-gray-50 p-3 text-sm'>
              <p>
                Quoted total: <b>{inr(lv.quoted_total)}</b>
              </p>
              <p>
                Leveled price (base): <b>{inr(lv.leveled_base)}</b>{' '}
                {lv.partial ? (
                  <span className='text-orange-700'>Partial (lower bound / estimate)</span>
                ) : (
                  <span className='text-green-700'>Complete</span>
                )}
              </p>
              {lv.partial && (
                <p>
                  Range: {inr(lv.leveled_low)} to {inr(lv.leveled_high)}
                </p>
              )}
              {lv.adjustments.map((a) => (
                <p key={a.item_no} className='text-xs'>
                  Adjustment: {a.item} ({a.reason}){' '}
                  {a.base !== null ? inr(a.low) + ' / ' + inr(a.base) + ' / ' + inr(a.high) : 'unresolved'} [
                  {a.label}]
                </p>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}