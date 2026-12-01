
import { useEffect, useState } from 'react';
import type { USP1AnalysisResult } from './types';
import UploadPage from './pages/UploadPage';
import ComparisonPage from './pages/ComparisonPage';

type Page = 'upload' | 'comparison' | 'recommendation' | 'review';

const tabs: { id: Page; label: string }[] = [
  { id: 'upload', label: '1. Upload' },
  { id: 'comparison', label: '2. Comparison' },
  { id: 'recommendation', label: '3. Recommendation' },
  { id: 'review', label: '4. Review and approve' },
];

export default function App() {
  const [page, setPage] = useState<Page>('upload');
  const [result, setResult] = useState<USP1AnalysisResult | null>(null);
  const [health, setHealth] = useState('checking...');

  useEffect(() => {
    fetch('http://127.0.0.1:8001/health')
      .then(async (response) => {
        if (!response.ok) {
          throw new Error('Backend unavailable');
        }
        const data = await response.json();
        setHealth(String(data.status ?? 'connected'));
      })
      .catch(() => setHealth('not reachable'));
  }, []);

  return (
    <div className="mx-auto max-w-5xl p-6">
      <h1 className="text-2xl font-bold text-blue-700">TenderLens</h1>

      <p className="mb-1 text-sm text-gray-600">
        Do not just compare bids. Make smarter procurement decisions.
      </p>

      <p className="mb-4 text-xs text-gray-500">
        Backend: {health} | Data: {result ? 'Live USP1 analysis' : 'Awaiting analysis'}
      </p>

      <nav className="mb-6 flex flex-wrap gap-2">
        {tabs.map((tab) => {
          const disabled =
            (tab.id === 'comparison' && !result) ||
            tab.id === 'recommendation' ||
            tab.id === 'review';

          return (
            <button
              key={tab.id}
              disabled={disabled}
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

      {page === 'upload' && (
        <UploadPage
          onResult={(analysisResult) => {
            setResult(analysisResult);
            setPage('comparison');
          }}
        />
      )}

      {page === 'comparison' && result && (
        <ComparisonPage result={result} />
      )}

      {page === 'recommendation' && (
        <p className="rounded-lg border bg-white p-5 text-gray-600">
          Recommendation integration is coming with USP3.
        </p>
      )}

      {page === 'review' && (
        <p className="rounded-lg border bg-white p-5 text-gray-600">
          Review and approval integration is coming next.
        </p>
      )}
    </div>
  );
}
