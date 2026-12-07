
import type {
  USP1AnalysisResult,
  RecommendationPrimaryPick,
  RecommendationAlternate,
  FixToWinVendor,
} from '../types';
import { inr } from '../format';
import { useState } from 'react';
import { simulatePriceReduction } from '../services/analysisApi';
import type { WhatIfScenarioResult } from '../services/analysisApi';

const statusLabel: Record<string, string> = {
  RECOMMENDED: 'Recommended',
  RECOMMENDED_SUBJECT_TO_CLARIFICATION:
    'Recommended subject to clarification',
  NOT_RECOMMENDED: 'Not recommended',
  NO_RECOMMENDATION: 'No recommendation',
};

function formatStatus(value: string) {
  return value.replaceAll('_', ' ');
}

function PriceRange({
  low,
  base,
  high,
}: {
  low: number | null | undefined;
  base: number | null | undefined;
  high: number | null | undefined;
}) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
      <div className="rounded-lg bg-gray-50 p-3">
        <p className="text-xs text-gray-500">Low estimate</p>
        <p className="font-semibold">
          {low != null ? inr(low) : 'Not available'}
        </p>
      </div>
      <div className="rounded-lg bg-blue-50 p-3">
        <p className="text-xs text-gray-500">Base estimate</p>
        <p className="font-semibold">
          {base != null ? inr(base) : 'Not available'}
        </p>
      </div>
      <div className="rounded-lg bg-gray-50 p-3">
        <p className="text-xs text-gray-500">High estimate</p>
        <p className="font-semibold">
          {high != null ? inr(high) : 'Not available'}
        </p>
      </div>
    </div>
  );
}

function ScopeIssues({
  issues,
}: {
  issues: Array<{
    item: string;
    status: string;
    issue: string | null;
  }>;
}) {
  if (issues.length === 0) {
    return (
      <p className="text-sm text-green-700">
        No scope issues reported.
      </p>
    );
  }

  return (
    <div className="space-y-2">
      {issues.map((issue, index) => (
        <div
          key={`${issue.item}-${index}`}
          className="rounded border border-orange-200 bg-orange-50 p-3"
        >
          <p className="font-medium text-sm">{issue.item}</p>
          <p className="text-xs text-orange-800">
            {formatStatus(issue.status)}
          </p>
          {issue.issue && (
            <p className="mt-1 text-sm text-gray-700">
              {issue.issue}
            </p>
          )}
        </div>
      ))}
    </div>
  );
}

function PrimaryPick({
  pick,
}: {
  pick: RecommendationPrimaryPick;
}) {
  return (
    <section className="space-y-4 rounded-xl border-2 border-green-300 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-green-700">
            Primary vendor
          </p>
          <h2 className="text-xl font-bold">
            {pick.vendor}
          </h2>
        </div>
        <span className="rounded-full bg-green-100 px-3 py-1 text-xs font-semibold text-green-800">
          Primary pick
        </span>
      </div>

      <p className="text-sm text-gray-700">{pick.reason}</p>

      <PriceRange
        low={pick.leveled_low}
        base={pick.leveled_base}
        high={pick.leveled_high}
      />

      <div className="flex flex-wrap gap-2 text-xs">
        <span className="rounded bg-gray-100 px-3 py-1">
          Price status: {formatStatus(pick.price_status)}
        </span>
        {pick.is_partial && (
          <span className="rounded bg-orange-100 px-3 py-1 text-orange-800">
            Partial quotation
          </span>
        )}
      </div>

      <div>
        <h3 className="mb-2 font-semibold">Scope issues</h3>
        <ScopeIssues issues={pick.scope_issues} />
      </div>
    </section>
  );
}

function AlternateCard({
  vendor,
}: {
  vendor: RecommendationAlternate;
}) {
  return (
    <section className="rounded-lg border bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-bold">{vendor.vendor}</h3>
        <span className="rounded bg-blue-100 px-2 py-1 text-xs text-blue-800">
          Compliant alternate
        </span>
      </div>

      <p className="mt-2 text-sm text-gray-700">{vendor.reason}</p>

      <div className="mt-3 grid grid-cols-2 gap-3 text-sm">
        <div>
          <p className="text-xs text-gray-500">Leveled base</p>
          <p className="font-semibold">{inr(vendor.leveled_base)}</p>
        </div>
        <div>
          <p className="text-xs text-gray-500">Price gap</p>
          <p className="font-semibold">{inr(vendor.price_gap)}</p>
        </div>
      </div>

      <div className="mt-3">
        <p className="mb-2 text-sm font-semibold">Scope issues</p>
        <ScopeIssues issues={vendor.scope_issues} />
      </div>
    </section>
  );
}

function FixToWinCard({
  data,
}: {
  data: FixToWinVendor;
}) {
  return (
    <section className="space-y-4 rounded-lg border bg-white p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-bold">{data.vendor}</h3>
        <span className="rounded bg-purple-100 px-2 py-1 text-xs text-purple-800">
          {formatStatus(data.contender_status)}
        </span>
      </div>

      {data.is_primary_pick && (
        <p className="text-xs font-semibold text-green-700">
          Current primary pick
        </p>
      )}

      <p className="text-sm text-gray-600">{data.warning}</p>

      <div>
        <h4 className="mb-2 text-sm font-semibold">Estimated fix cost</h4>
        {data.fix_estimates.length === 0 ? (
          <p className="rounded-lg bg-gray-50 p-3 text-sm text-gray-700">
            {data.unresolved_items.length > 0
              ? 'Fix cost unavailable. Some items still require clarification.'
              : data.is_primary_pick
                ? 'No corrective action identified. This vendor is the current primary pick.'
                : 'No technical or scope fix identified. Check the price-cut target separately, if applicable.'}
          </p>
        ) : (
          <PriceRange
            low={data.estimated_fix_cost.low}
            base={data.estimated_fix_cost.base}
            high={data.estimated_fix_cost.high}
          />
        )}
      </div>

      <div>
        <h4 className="mb-2 text-sm font-semibold">
          Break-even budget
        </h4>
        <PriceRange
          low={data.break_even_budget.low}
          base={data.break_even_budget.base}
          high={data.break_even_budget.high}
        />
      </div>

      {data.blockers.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Blockers</h4>
          <div className="space-y-2">
            {data.blockers.map((blocker, index) => {
              const item = String(blocker.item ?? 'Unspecified item');
              const type = String(blocker.type ?? 'ISSUE');
              const issue = String(
                blocker.issue ?? blocker.status ?? 'Further review required',
              );

              return (
                <div
                  key={`${item}-${index}`}
                  className="rounded border bg-gray-50 p-3 text-sm"
                >
                  <p className="font-medium">{item}</p>
                  <p className="text-xs text-gray-500">
                    {formatStatus(type)}
                  </p>
                  <p className="mt-1 text-gray-700">{issue}</p>
                  {typeof blocker.cost_treatment === 'string' && blocker.cost_treatment.trim() !== '' && (
                    <p className="mt-2 rounded bg-blue-50 p-2 text-xs text-blue-800">
                      {blocker.cost_treatment}
                    </p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {data.fix_estimates.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">Fix estimates</h4>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b text-gray-500">
                  <th className="py-2 pr-3">Item</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Base estimate</th>
                  <th className="py-2">Source</th>
                </tr>
              </thead>
              <tbody>
                {data.fix_estimates.map((estimate, index) => (
                  <tr
                    key={`${estimate.item}-${index}`}
                    className="border-b"
                  >
                    <td className="py-2 pr-3">{estimate.item}</td>
                    <td className="py-2 pr-3">
                      {formatStatus(estimate.status)}
                    </td>
                    <td className="py-2 pr-3">
                      {estimate.base != null
                        ? inr(estimate.base)
                        : 'Unavailable'}
                    </td>
                    <td className="py-2">{estimate.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {data.unresolved_items.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-semibold text-orange-800">
            Unresolved items
          </h4>
          <ul className="list-disc space-y-1 pl-5 text-sm text-gray-700">
            {data.unresolved_items.map((item, index) => (
              <li key={`${item.item}-${index}`}>
                <strong>{item.item}:</strong> {item.reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      {data.price_cut_target && (
        <div className="rounded-lg bg-blue-50 p-3">
          <h4 className="text-sm font-semibold">Price-cut target</h4>
          <p className="mt-1 text-sm">
            Target price: <strong>{data.price_cut_target.target_price}</strong>
          </p>
          <p className="text-xs text-gray-600">
            Required reduction: more than{' '}
            {inr(data.price_cut_target.must_be_more_than)}
          </p>
        </div>
      )}

      {data.clarification_draft && (
        <div>
          <h4 className="mb-2 text-sm font-semibold">
            Clarification draft
          </h4>
          <pre className="whitespace-pre-wrap rounded-lg bg-gray-50 p-3 text-sm">
            {data.clarification_draft}
          </pre>
        </div>
      )}
    </section>
  );
}

export default function RecommendationPage({
  result,
}: {
  result: USP1AnalysisResult;
}) {
  const rec = result.recommendation;
  const fix = result.fix_to_win;

  const [selectedVendor, setSelectedVendor] = useState(
    rec.primary_pick?.vendor ?? Object.keys(result.vendors)[0] ?? '',
  );

  const [reduction, setReduction] = useState('');
  const [scenario, setScenario] = useState<WhatIfScenarioResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleWhatIfSimulation() {
    const amount = Number(reduction);

    if (!selectedVendor) {
      setError('Please select a vendor.');
      return;
    }

    if (!Number.isFinite(amount) || amount <= 0) {
      setError('Enter a valid price reduction greater than zero.');
      return;
    }

    setLoading(true);
    setError('');
    setScenario(null);

    try {
      const response = await simulatePriceReduction(
        result.analysis_id,
        selectedVendor,
        amount,
      );

      setScenario(response);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to run What-If simulation.',
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-bold">Award Recommendation</h1>
        <p className="mt-1 text-sm text-gray-500">
          Evidence-based vendor decision support. The final award decision
          remains with your evaluation team.
        </p>
      </header>

      <section className="rounded-lg border bg-blue-50 p-4">
        <p className="text-xs font-semibold uppercase text-blue-700">
          Recommendation status
        </p>
        <h2 className="mt-1 text-lg font-bold text-blue-950">
          {statusLabel[rec.recommendation_status] ??
            rec.recommendation_status}
        </h2>
        <p className="mt-2 text-sm text-gray-700">{rec.explanation}</p>
      </section>

      {rec.primary_pick ? (
        <PrimaryPick pick={rec.primary_pick} />
      ) : (
        <section className="rounded-lg border border-orange-200 bg-orange-50 p-4">
          <h2 className="font-bold text-orange-900">
            No primary vendor selected
          </h2>
          <p className="mt-1 text-sm text-gray-700">
            The available evidence is insufficient to make a recommendation.
          </p>
        </section>
      )}

      <section className="rounded-lg border bg-white p-4">
        <h2 className="font-bold">Decision confidence and price gap</h2>
        
      {/* WHAT-IF PRICE REDUCTION SIMULATOR */}
      <section className="space-y-4 rounded-xl border border-blue-200 bg-white p-5">
        <div>
          <h2 className="text-xl font-bold">What-If Simulator</h2>
          <p className="mt-1 text-sm text-gray-500">
            Simulate a hypothetical vendor price reduction and see whether
            the award recommendation changes.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-2 block text-sm font-semibold">
              Select vendor
            </label>
            <select
              value={selectedVendor}
              onChange={(event) => {
                setSelectedVendor(event.target.value);
                setScenario(null);
                setError('');
              }}
              className="w-full rounded-lg border p-3 text-sm"
            >
              {Object.keys(result.vendors).map((vendor) => (
                <option key={vendor} value={vendor}>
                  {vendor}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-2 block text-sm font-semibold">
              Hypothetical price reduction (₹)
            </label>
            <input
              type="number"
              min="1"
              step="1"
              value={reduction}
              onChange={(event) => {
                setReduction(event.target.value);
                setScenario(null);
                setError('');
              }}
              placeholder="Example: 2000"
              className="w-full rounded-lg border p-3 text-sm"
            />
          </div>
        </div>

        <button
          type="button"
          onClick={handleWhatIfSimulation}
          disabled={loading || !selectedVendor}
          className="rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? 'Simulating...' : 'Run What-If Simulation'}
        </button>

        {error && (
          <p className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}

        {scenario && (
          <div className="space-y-4 rounded-lg border bg-gray-50 p-4">
            <div>
              <h3 className="font-bold">Simulation Results</h3>
              <p className="mt-1 text-xs text-gray-500">
                Hypothetical scenario only — saved analysis is unchanged.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-lg bg-white p-3">
                <p className="text-xs text-gray-500">Original recommendation</p>
                <p className="mt-1 font-bold">
                  {scenario.original_primary_pick ?? 'No recommendation'}
                </p>
              </div>

              <div className="rounded-lg bg-white p-3">
                <p className="text-xs text-gray-500">Simulated recommendation</p>
                <p className="mt-1 font-bold text-blue-700">
                  {scenario.simulated_primary_pick ?? 'No recommendation'}
                </p>
              </div>

              <div className="rounded-lg bg-white p-3">
                <p className="text-xs text-gray-500">Original quoted price</p>
                <p className="mt-1 font-semibold">
                  {inr(scenario.original_quoted_price)}
                </p>
              </div>

              <div className="rounded-lg bg-white p-3">
                <p className="text-xs text-gray-500">Simulated quoted price</p>
                <p className="mt-1 font-semibold">
                  {inr(scenario.simulated_quoted_price)}
                </p>
              </div>
            </div>

            <p className={`rounded-lg p-3 text-sm font-semibold ${
              scenario.recommendation_changed
                ? 'bg-green-100 text-green-800'
                : 'bg-blue-100 text-blue-800'
            }`}>
              {scenario.recommendation_changed
                ? 'The award recommendation has changed in this scenario.'
                : 'The award recommendation remains unchanged in this scenario.'}
            </p>

            <p className="text-xs leading-relaxed text-gray-600">
              {scenario.disclaimer}
            </p>
          </div>
        )}
      </section>
      
    <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="rounded bg-gray-50 p-3">
            <p className="text-xs text-gray-500">Lead margin</p>
            <p className="font-semibold">
              {rec.lead_margin != null ? inr(rec.lead_margin) : 'Unavailable'}
            </p>
          </div>
          <div className="rounded bg-gray-50 p-3">
            <p className="text-xs text-gray-500">Lead margin %</p>
            <p className="font-semibold">
              {rec.lead_margin_percent != null
                ? `${rec.lead_margin_percent.toFixed(2)}%`
                : 'Unavailable'}
            </p>
          </div>
          <div className="rounded bg-gray-50 p-3">
            <p className="text-xs text-gray-500">Close call</p>
            <p className="font-semibold">
              {rec.close_call ? 'Yes — review carefully' : 'No'}
            </p>
          </div>
        </div>
      </section>

      {rec.alternates.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold">Compliant alternates</h2>
          {rec.alternates.map((vendor) => (
            <AlternateCard key={vendor.vendor} vendor={vendor} />
          ))}
        </section>
      )}

      {rec.not_recommended.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold">Not recommended</h2>
          {rec.not_recommended.map((vendor) => (
            <div
              key={vendor.vendor}
              className="rounded-lg border border-red-200 bg-white p-4"
            >
              <h3 className="font-bold">{vendor.vendor}</h3>
              <p className="mt-1 text-xs text-red-700">
                {formatStatus(vendor.eligibility)}
              </p>
              <p className="mt-2 text-sm text-gray-700">{vendor.reason}</p>
            </div>
          ))}
        </section>
      )}

      {rec.insufficient_information.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold">Insufficient information</h2>
          {rec.insufficient_information.map((vendor) => (
            <div key={vendor.vendor} className="rounded-lg border p-4">
              <h3 className="font-bold">{vendor.vendor}</h3>
              <p className="mt-1 text-sm text-gray-700">{vendor.reason}</p>
            </div>
          ))}
        </section>
      )}

      <section className="space-y-3">
        <div>
          <h2 className="text-xl font-bold">Fix-to-Win Advisor</h2>
          <p className="mt-1 text-sm text-gray-500">
            Shows what vendors may need to fix to become stronger contenders.
            These estimates do not automatically change the current award
            recommendation.
          </p>
        </div>

        {fix.status === 'NO_PRIMARY_PICK' && (
          <p className="rounded-lg bg-orange-50 p-3 text-sm text-orange-800">
            No primary pick is currently available for Fix-to-Win analysis.
          </p>
        )}

        {Object.values(fix.vendors).map((vendor) => (
          <FixToWinCard key={vendor.vendor} data={vendor} />
        ))}
      </section>

      <p className="rounded-lg border bg-gray-50 p-3 text-xs text-gray-600">
        Important: Fix-to-Win estimates and clarification drafts are decision
        support only. A revised vendor quotation must be uploaded and analyzed
        again before changing the award decision.
      </p>
    </div>
  );
}
