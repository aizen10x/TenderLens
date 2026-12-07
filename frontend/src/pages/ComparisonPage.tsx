
import type { USP1AnalysisResult, VendorSpecificationAnalysis } from '../types';
import { inr } from '../format';

const badge: Record<string, string> = {
  INCLUDED: 'bg-green-100 text-green-800',
  EXPLICITLY_EXCLUDED: 'bg-red-100 text-red-800',
  NOT_MENTIONED: 'bg-yellow-100 text-yellow-800',
  PARTIALLY_INCLUDED: 'bg-orange-100 text-orange-800',
  AMBIGUOUS_MAPPING: 'bg-purple-100 text-purple-800',
};

export default function ComparisonPage({
  result,
}: {
  result: USP1AnalysisResult;
}) {
  const similarity = result.bid_similarity_analysis;

  return (
    <div className="space-y-8">
      {/* USP 1: VENDOR COMPARISON */}

      <div className="rounded-xl border border-gray-200 bg-white p-4">
        <h2 className="text-lg font-bold text-gray-900">
          USP1 - Vendor Bid Comparison
        </h2>
        <p className="mt-1 text-sm text-gray-600">
          BOQ: {result.boq_file} | Vendors analyzed: {result.vendor_count}
        </p>
      </div>

      {Object.entries(result.vendors).map(([vendor, data]) => {
        const lv = data.leveled_price;
        const safeSpecAnalysis: VendorSpecificationAnalysis =
          data.specification_analysis ?? {
            eligibility: 'INSUFFICIENT_INFORMATION',
            total_items_analyzed: 0,
            classification_counts: {},
            items: [],
          };

        return (
          <section
            key={vendor}
            className="space-y-4 rounded-xl border border-gray-200 bg-white p-5"
          >
            <div>
              <h2 className="text-xl font-bold text-gray-900">
                {vendor}
              </h2>
              <p className="text-xs text-gray-500">
                {data.scope_analysis.total_analyzed_items} of{' '}
                {data.scope_analysis.total_boq_items} BOQ items analyzed
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b bg-gray-50">
                    <th className="p-2">Item</th>
                    <th className="p-2">Status</th>
                    <th className="p-2">BOQ Qty</th>
                    <th className="p-2">Vendor Qty</th>
                    <th className="p-2">Unit</th>
                    <th className="p-2">Issue</th>
                  </tr>
                </thead>

                <tbody>
                  {data.scope_analysis.items.map((item, index) => (
                    <tr key={`${item.item}-${index}`} className="border-b">
                      <td className="p-2 font-medium">{item.item}</td>

                      <td className="p-2">
                        <span
                          className={`rounded px-2 py-1 text-xs ${
                            badge[item.status] ?? 'bg-gray-100 text-gray-700'
                          }`}
                        >
                          {item.status.replaceAll('_', ' ')}
                        </span>
                      </td>

                      <td className="p-2">
                        {item.boq_quantity ?? '-'}
                      </td>

                      <td className="p-2">
                        {item.vendor_quantity ?? '-'}
                      </td>

                      <td className="p-2">{item.unit ?? '-'}</td>

                      <td className="p-2 text-xs text-gray-600">
                        {item.issue ?? '-'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* USP 2: TECHNICAL SPECIFICATION CHECK */}

            <section className="space-y-4 rounded-lg border border-blue-200 bg-blue-50/40 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
                    USP 2
                  </p>
                  <h3 className="text-lg font-bold text-gray-900">
                    Technical Specification Check
                  </h3>
                  <p className="text-sm text-gray-600">
                    Detects specification downgrades and missing technical information.
                  </p>
                </div>

                <span className={`rounded-full px-3 py-1 text-xs font-semibold ${
                  safeSpecAnalysis.eligibility === 'COMPLIANT'
                    ? 'bg-green-100 text-green-800'
                    : safeSpecAnalysis.eligibility === 'NON_COMPLIANT_MANDATORY'
                      ? 'bg-red-100 text-red-800'
                      : 'bg-yellow-100 text-yellow-800'
                }`}>
                  {safeSpecAnalysis.eligibility.replaceAll('_', ' ')}
                </span>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="rounded-lg bg-white p-3">
                  <p className="text-xs text-gray-500">
                    Technical Items Analyzed
                  </p>
                  <p className="text-2xl font-bold text-gray-900">
                    {safeSpecAnalysis.total_items_analyzed}
                  </p>
                </div>

                <div className="rounded-lg bg-white p-3">
                  <p className="text-xs text-gray-500">
                    Mandatory Eligibility
                  </p>
                  <p className="mt-1 text-sm font-bold text-gray-900">
                    {safeSpecAnalysis.eligibility.replaceAll('_', ' ')}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                {Object.entries(safeSpecAnalysis.classification_counts).map(
                  ([classification, count]) => (
                    <span
                      key={classification}
                      className="rounded-full bg-white px-3 py-1 text-xs font-medium text-gray-700"
                    >
                      {classification.replaceAll('_', ' ')}: {count}
                    </span>
                  )
                )}
              </div>

              {safeSpecAnalysis.items.length === 0 ? (
                <div className="rounded-lg bg-white p-4 text-sm text-gray-600">
                  {data.specification_analysis == null
                    ? 'Technical data is unavailable in this saved analysis. Re-run the analysis to generate technical findings.'
                    : 'No BOQ technical specifications were available for comparison.'}
                </div>
              ) : (
                <div className="overflow-x-auto rounded-lg bg-white">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b bg-gray-100">
                        <th className="p-3">Item</th>
                        <th className="p-3">Mandatory</th>
                        <th className="p-3">Required Spec</th>
                        <th className="p-3">Offered Spec</th>
                        <th className="p-3">Result</th>
                      </tr>
                    </thead>

                    <tbody>
                      {safeSpecAnalysis.items.map((spec, index) => (
                        <tr
                          key={`${spec.item}-${index}`}
                          className="border-b last:border-0"
                        >
                          <td className="p-3 font-medium text-gray-900">
                            {spec.item}
                          </td>
                          <td className="p-3">
                            {spec.mandatory ? 'Yes' : 'No'}
                          </td>
                          <td className="p-3">
                            {spec.required_spec ?? 'Not specified'}
                          </td>
                          <td className="p-3">
                            {spec.offered_spec ?? 'Not provided'}
                          </td>
                          <td className="p-3">
                            <span className={`inline-block rounded px-2 py-1 text-xs font-semibold ${
                              spec.classification === 'COMPLIANT'
                                ? 'bg-green-100 text-green-800'
                                : spec.classification === 'DOWNGRADE'
                                  ? 'bg-red-100 text-red-800'
                                  : spec.classification === 'CLARIFICATION_REQUIRED'
                                    ? 'bg-yellow-100 text-yellow-800'
                                    : 'bg-gray-100 text-gray-700'
                            }`}>
                              {spec.classification.replaceAll('_', ' ')}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {safeSpecAnalysis.items.some((spec) => spec.reason) && (
                <div className="space-y-2">
                  <h4 className="text-sm font-semibold text-gray-800">
                    Technical Findings & Evidence
                  </h4>
                  {safeSpecAnalysis.items
                    .filter((spec) => spec.reason)
                    .map((spec, index) => (
                      <div
                        key={`${spec.item}-reason-${index}`}
                        className="rounded-lg bg-white p-3 text-sm"
                      >
                        <p className="font-semibold text-gray-900">
                          {spec.item}
                        </p>
                        <p className="mt-1 text-gray-600">{spec.reason}</p>
                      </div>
                    ))}
                </div>
              )}
            </section>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-lg bg-gray-50 p-3">
                <p className="text-xs text-gray-500">Quoted Price</p>
                <p className="text-lg font-bold">
                  {inr(data.quoted_total)}
                </p>
              </div>

              <div className="rounded-lg bg-blue-50 p-3">
                <p className="text-xs text-gray-500">Leveled Base Price</p>
                <p className="text-lg font-bold text-blue-800">
                  {inr(lv.leveled_base)}
                </p>
                <p className="mt-1 text-xs">
                  {lv.price_status.replaceAll('_', ' ')}
                </p>
              </div>
            </div>

            {lv.is_partial && (
              <div className="rounded-lg bg-orange-50 p-3 text-sm text-orange-800">
                <p className="font-semibold">
                  Estimated / Partial Price Range
                </p>
                <p>
                  Low: {inr(lv.leveled_low)} | Base: {inr(lv.leveled_base)} |
                  High: {inr(lv.leveled_high)}
                </p>
              </div>
            )}

            {lv.adjustments.length > 0 && (
              <div>
                <h3 className="mb-2 font-semibold">
                  Price Adjustments
                </h3>

                {lv.adjustments.map((adjustment, index) => (
                  <div
                    key={`${adjustment.description}-${index}`}
                    className="mb-2 rounded-lg border border-orange-200 p-3 text-sm"
                  >
                    <p className="font-medium">
                      {adjustment.description}
                    </p>
                    <p>
                      Low: {inr(adjustment.low)} | Base:{' '}
                      {inr(adjustment.base)} | High:{' '}
                      {inr(adjustment.high)}
                    </p>
                    <p className="text-xs text-gray-600">
                      {adjustment.source} - {adjustment.status}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {lv.estimated_items.length > 0 && (
              <p className="text-sm text-orange-700">
                Estimated items: {lv.estimated_items.join(', ')}
              </p>
            )}

            {lv.unresolved_items.length > 0 && (
              <p className="text-sm text-red-700">
                Unresolved items: {lv.unresolved_items.join(', ')}
              </p>
            )}

            {data.validation_errors.length > 0 && (
              <div className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                <p className="font-semibold">Validation Errors</p>
                <ul className="list-disc pl-5">
                  {data.validation_errors.map((error, index) => (
                    <li key={index}>
                      {typeof error === 'string'
                        ? error
                        : JSON.stringify(error)}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>
        );
      })}

      {/* SUPPORTING FEATURE 2: BID SIMILARITY DETECTOR */}

      <section className="space-y-5 rounded-xl border border-gray-200 bg-white p-5">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
                Supporting Feature 02
              </p>
              <h2 className="mt-1 text-xl font-bold text-gray-900">
                Bid Similarity Detector
              </h2>
            </div>

            <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-700">
              Pattern Analysis
            </span>
          </div>

          <p className="mt-2 text-sm text-gray-600">
            Identifies unusual similarities in vendor pricing and
            quotation patterns to support procurement transparency.
          </p>
        </div>

        {/* SUMMARY CARDS */}

        <div className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-lg bg-gray-50 p-4">
            <p className="text-xs text-gray-500">
              Vendors Analyzed
            </p>
            <p className="mt-1 text-2xl font-bold text-gray-900">
              {similarity.vendors_analyzed}
            </p>
          </div>

          <div className="rounded-lg bg-gray-50 p-4">
            <p className="text-xs text-gray-500">
              Vendor Pairs Compared
            </p>
            <p className="mt-1 text-2xl font-bold text-gray-900">
              {similarity.vendor_pairs_compared}
            </p>
          </div>

          <div className="rounded-lg bg-gray-50 p-4">
            <p className="text-xs text-gray-500">
              Pairs Flagged
            </p>
            <p className="mt-1 text-2xl font-bold text-orange-700">
              {similarity.flagged_pairs_count}
            </p>
          </div>
        </div>

        {/* DETECTION RESULTS */}

        <div>
          <h3 className="mb-3 font-semibold text-gray-900">
            Detected Similarity Patterns
          </h3>

          {similarity.flagged_pairs.length === 0 ? (
            <div className="rounded-lg border border-gray-200 bg-gray-50 p-5">
              <p className="font-semibold text-gray-800">
                No unusual patterns flagged
              </p>
              <p className="mt-1 text-sm text-gray-600">
                No vendor pairs crossed the current similarity
                detection thresholds.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {similarity.flagged_pairs.map((pair, index) => (
                <div
                  key={`${pair.vendor_a}-${pair.vendor_b}-${index}`}
                  className="space-y-4 rounded-lg border border-orange-200 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="font-semibold text-gray-900">
                        {pair.vendor_a} vs {pair.vendor_b}
                      </p>
                      <p className="text-xs text-gray-500">
                        {pair.common_items_count} common items compared
                      </p>
                    </div>

                    <span className="rounded-full bg-orange-100 px-3 py-1 text-xs font-semibold text-orange-800">
                      Pattern flagged
                    </span>
                  </div>

                  {/* SIMILARITY METRICS */}

                  <div className="grid gap-3 sm:grid-cols-2">
                    <div className="rounded-lg bg-gray-50 p-3">
                      <p className="text-xs text-gray-500">
                        Average Price Difference
                      </p>
                      <p className="mt-1 text-lg font-bold text-gray-900">
                        {pair.average_price_difference_percent !== null
                          ? `${pair.average_price_difference_percent}%`
                          : 'N/A'}
                      </p>
                    </div>

                    <div className="rounded-lg bg-gray-50 p-3">
                      <p className="text-xs text-gray-500">
                        Item Order Similarity
                      </p>
                      <p className="mt-1 text-lg font-bold text-gray-900">
                        {pair.item_order_similarity_percent}%
                      </p>
                    </div>
                  </div>

                  {/* INDICATORS */}

                  <div>
                    <p className="mb-2 text-sm font-semibold text-gray-800">
                      Identified Indicators
                    </p>

                    <div className="space-y-2">
                      {pair.indicators.map((indicator, indicatorIndex) => (
                        <div
                          key={`${indicator.type}-${indicatorIndex}`}
                          className="rounded-lg bg-orange-50 p-3"
                        >
                          <p className="text-sm font-semibold text-orange-900">
                            {indicator.type.replaceAll('_', ' ')}
                          </p>
                          <p className="mt-1 text-sm text-orange-800">
                            {indicator.description}
                          </p>
                          <p className="mt-1 text-xs text-orange-700">
                            Evidence count: {indicator.evidence_count}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* SIMILAR PRICES */}

                  {pair.similar_price_matches.length > 0 && (
                    <div>
                      <p className="mb-2 text-sm font-semibold text-gray-800">
                        Similar Item Pricing
                      </p>

                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-sm">
                          <thead>
                            <tr className="border-b bg-gray-50">
                              <th className="p-2">Item</th>
                              <th className="p-2">Vendor A Rate</th>
                              <th className="p-2">Vendor B Rate</th>
                              <th className="p-2">Difference</th>
                            </tr>
                          </thead>

                          <tbody>
                            {pair.similar_price_matches.map((match, matchIndex) => (
                              <tr
                                key={`${match.item}-${matchIndex}`}
                                className="border-b"
                              >
                                <td className="p-2 font-medium">
                                  {match.item}
                                </td>
                                <td className="p-2">
                                  {inr(match.vendor_a_rate)}
                                </td>
                                <td className="p-2">
                                  {inr(match.vendor_b_rate)}
                                </td>
                                <td className="p-2 font-semibold text-orange-700">
                                  {match.difference_percent}%
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* ALL PAIR COMPARISONS */}

        {similarity.all_comparisons.length > 0 && (
          <details className="rounded-lg border border-gray-200 p-4">
            <summary className="cursor-pointer text-sm font-semibold text-gray-800">
              View all vendor pair comparisons (
              {similarity.all_comparisons.length})
            </summary>

            <div className="mt-3 space-y-2">
              {similarity.all_comparisons.map((pair, index) => (
                <div
                  key={`${pair.vendor_a}-${pair.vendor_b}-${index}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-gray-50 p-3 text-sm"
                >
                  <span className="font-medium">
                    {pair.vendor_a} vs {pair.vendor_b}
                  </span>

                  <span className="text-gray-600">
                    {pair.common_items_count} common items
                  </span>

                  <span
                    className={
                      pair.suspicious_pattern_found
                        ? 'font-semibold text-orange-700'
                        : 'text-green-700'
                    }
                  >
                    {pair.suspicious_pattern_found
                      ? 'Pattern flagged'
                      : 'No pattern flagged'}
                  </span>
                </div>
              ))}
            </div>
          </details>
        )}

        {/* DISCLAIMER */}

        <div className="rounded-lg border border-blue-100 bg-blue-50 p-4">
          <p className="text-sm font-semibold text-blue-900">
            Important Analysis Disclaimer
          </p>
          <p className="mt-1 text-sm text-blue-800">
            {similarity.disclaimer}
          </p>
          <p className="mt-2 text-xs text-blue-700">
            Similarity indicators are preliminary screening signals.
            They should be reviewed alongside supporting evidence
            before making procurement decisions.
          </p>
        </div>
      </section>
    </div>
  );
}
