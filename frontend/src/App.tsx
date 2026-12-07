
import { useCallback, useEffect, useState } from 'react';
import type { USP1AnalysisResult } from './types';
import UploadPage from './pages/UploadPage';
import ComparisonPage from './pages/ComparisonPage';
import RecommendationPage from './pages/RecommendationPage';
import ReviewPage from './pages/ReviewPage';
import AIChatPage from './pages/AIChatPage';

type Page = 'upload' | 'comparison' | 'recommendation' | 'review' | 'assistant';
type AnalysisHistoryItem = {
  analysis_id: string;
  boq_file: string | null;
  vendor_names: string[];
  suggested_vendor: string | null;
  created_at: string | null;
};

const API_BASE_URL = 'http://127.0.0.1:8000';
const STORAGE_KEY = 'tenderlens_last_analysis_id';


const tabs: { id: Page; label: string }[] = [
  { id: 'upload', label: '1. Upload' },
  { id: 'comparison', label: '2. Comparison' },
  { id: 'recommendation', label: '3. Recommendation' },
  { id: 'review', label: '4. Review and approve' },
  { id: 'assistant', label: '5. AI Assistant' },
];

export default function App() {
  const [page, setPage] = useState<Page>('upload');
  const [result, setResult] = useState<USP1AnalysisResult | null>(null);
  const [health, setHealth] = useState('checking...');
  const [restoring, setRestoring] = useState(true);

  const [history, setHistory] = useState<AnalysisHistoryItem[]>([]);
  const [historyExpanded, setHistoryExpanded] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState('');
  const [restoringId, setRestoringId] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError('');

    try {
      const response = await fetch('/api/analyses');

      if (!response.ok) {
        throw new Error('Unable to load previous analyses.');
      }

      const data: AnalysisHistoryItem[] = await response.json();
      setHistory(Array.isArray(data) ? data : []);
    } catch (error) {
      setHistoryError(
        error instanceof Error ? error.message : 'History loading failed.',
      );
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
fetch(`${API_BASE_URL}/health`)
    .then(async (response) => {
        if (!response.ok) {
          throw new Error('Backend unavailable');
        }

        const data = await response.json();
        setHealth(String(data.status ?? 'connected'));
      })
      .catch(() => setHealth('not reachable'));

    void loadHistory();
  }, [loadHistory]);

  const restoreAnalysis = async (analysisId: string) => {
    setRestoringId(analysisId);
    setHistoryError('');

    try {
      const response = await fetch(
        `/api/analyses/${encodeURIComponent(analysisId)}`,
      );

      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        throw new Error(
          errorData?.detail ?? 'Unable to restore this analysis.',
        );
      }

      const restoredResult: USP1AnalysisResult = await response.json();

      if (
        restoredResult.analysis_id !== analysisId ||
        !restoredResult.vendors ||
        !restoredResult.recommendation
      ) {
        throw new Error('The saved analysis has an invalid result structure.');
      }

      setResult(restoredResult);
      setPage('comparison');
    } catch (error) {
      setHistoryError(
        error instanceof Error ? error.message : 'Analysis restoration failed.',
      );
    } finally {
      setRestoringId(null);
    }
  };

  useEffect(() => {
    const restoreAnalysis = async () => {
      const savedAnalysisId = localStorage.getItem(STORAGE_KEY);

      if (!savedAnalysisId) {
        setRestoring(false);
        return;
      }

      try {
        const response = await fetch(
          `${API_BASE_URL}/api/analyses/${encodeURIComponent(savedAnalysisId)}`
        );

        if (!response.ok) {
          throw new Error('Could not restore saved analysis');
        }

        const savedResult: USP1AnalysisResult = await response.json();

        setResult(savedResult);
        // Keep Upload as the landing page after restoring saved data.
      } catch (error) {
        console.error('Analysis restoration failed:', error);
        setHealth('analysis restoration failed');
      } finally {
        setRestoring(false);
      }
    };

    restoreAnalysis();
  }, []);

  return (
    <div className="mx-auto max-w-5xl p-6">
      <h1 className="text-2xl font-bold text-blue-700">TenderLens</h1>

      <p className="mb-1 text-sm text-gray-600">
        Do not just compare bids. Make smarter procurement decisions.
      </p>

      <p className="mb-4 text-xs text-gray-500">
            Backend: {health} | Data: {restoring ? 'Restoring saved analysis...' : result ? 'Live USP1 analysis' : 'Awaiting analysis'}
      </p>

      <section className="mb-6 rounded-lg border border-gray-200 bg-white p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <button
  type="button"
  onClick={() => setHistoryExpanded((previous) => !previous)}
  aria-expanded={historyExpanded}
  className="flex items-center gap-2 text-lg font-semibold text-gray-800"
>
  Previous Analyses
  <span>{historyExpanded ? '▲' : '▼'}</span>
</button>
            <p className="text-xs text-gray-500">
              Restore a previously saved tender analysis.
            </p>
          </div>

          <button
            onClick={() => void loadHistory()}
            disabled={historyLoading}
            className="rounded border border-gray-300 px-3 py-2 text-sm text-gray-700 hover:bg-gray-100 disabled:opacity-50"
          >
            {historyLoading ? 'Refreshing...' : 'Refresh history'}
          </button>
        </div>

        <div hidden={!historyExpanded}>
        {historyError && (
          <p className="mb-3 rounded bg-red-50 p-2 text-sm text-red-700">
            {historyError}
          </p>
        )}

        {historyLoading && history.length === 0 ? (
          <p className="text-sm text-gray-500">Loading saved analyses...</p>
        ) : history.length === 0 ? (
          <p className="text-sm text-gray-500">
            No previous analyses available yet.
          </p>
        ) : (
          <div className="space-y-2">
            {history.map((item) => (
              <div
                key={item.analysis_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded border border-gray-200 p-3"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-gray-800">
                    {item.boq_file || 'Untitled BOQ'}
                  </p>

                  <p className="text-xs text-gray-500">
                    {item.vendor_names.length} vendors
                    {item.suggested_vendor
                      ? ` | Suggested: ${item.suggested_vendor}`
                      : ''}
                  </p>

                  <p className="text-xs text-gray-400">
                    {item.created_at
                      ? new Date(item.created_at).toLocaleString()
                      : 'Date unavailable'}
                  </p>
                </div>

                <button
                  onClick={() => void restoreAnalysis(item.analysis_id)}
                  disabled={restoringId !== null}
                  className="rounded bg-blue-700 px-3 py-2 text-sm text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {restoringId === item.analysis_id
                    ? 'Restoring...'
                    : 'Restore analysis'}
                </button>
              </div>
            ))}
          </div>
        )}
        </div>
      </section>

      <nav className="mb-6 flex flex-wrap gap-2">
        {tabs.map((tab) => {
          const disabled =
            (tab.id === 'comparison' && !result) ||
            (tab.id === 'recommendation' && !result) ||
            (tab.id === 'review' && !result);

          return (
            <button
              key={tab.id}
              disabled={disabled || restoring}
              onClick={() => setPage(tab.id)}
              className={`rounded px-3 py-2 text-sm ${
                page === tab.id
                  ? 'bg-blue-700 text-white'
                  : 'bg-gray-200 text-gray-700 disabled:cursor-not-allowed disabled:opacity-40'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </nav>

      {restoring && (
        <p className="mb-4 text-sm text-blue-700">
          Restoring your previous TenderLens analysis...
        </p>
      )}

      {!restoring && page === 'upload' && (
        <UploadPage
          onResult={(analysisResult) => {
            setResult(analysisResult);
            localStorage.setItem(STORAGE_KEY, analysisResult.analysis_id);
            setPage('comparison');
            void loadHistory();
          }}
        />
      )}

      {page === 'comparison' && result && (
        <ComparisonPage result={result} />
      )}

      {page === 'recommendation' && result && (
        <RecommendationPage result={result} />
      )}

      {page === 'review' && result && (
        <ReviewPage result={result} />
      )}

      {page === 'assistant' && <AIChatPage analysisContext={result} />}
    </div>
  );
}
