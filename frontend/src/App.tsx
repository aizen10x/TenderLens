import { useEffect, useState } from 'react';
import type { AnalysisResult } from './types';
import UploadPage from './pages/UploadPage';
import ComparisonPage from './pages/ComparisonPage';
import RecommendationPage from './pages/RecommendationPage';
import ReviewPage from './pages/ReviewPage';

type Page = 'upload' | 'comparison' | 'recommendation' | 'review';

const tabs: { id: Page; label: string }[] = [
  { id: 'upload', label: '1. Upload' },
  { id: 'comparison', label: '2. Comparison' },
  { id: 'recommendation', label: '3. Recommendation' },
  { id: 'review', label: '4. Review and approve' },
];

export default function App() {
  const [page, setPage] = useState<Page>('upload');
  const [result, setResult] = useState<AnalysisResult | null>(null);
  const [health, setHealth] = useState('checking...');

  useEffect(() => {
    fetch('/health')
      .then((r) => r.json())
      .then((d) => setHealth(String(d.status)))
      .catch(() => setHealth('not reachable'));
  }, []);

  return (
    <div className='mx-auto max-w-5xl p-6'>
      <h1 className='text-2xl font-bold text-blue-700'>TenderLens</h1>
      <p className='mb-1 text-sm text-gray-600'>Do not just compare bids. Make smarter procurement decisions.</p>
      <p className='mb-4 text-xs text-gray-500'>Backend: {health} | Data: demo (mock)</p>
      <nav className='mb-6 flex gap-2'>
        {tabs.map((t) => (
          <button
            key={t.id}
            disabled={t.id !== 'upload' && !result}
            onClick={() => setPage(t.id)}
            className={`rounded px-3 py-1 text-sm ${
              page === t.id ? 'bg-blue-700 text-white' : 'bg-gray-200 disabled:opacity-40'
            }`}
          >
            {t.label}
          </button>
        ))}
      </nav>
      {page === 'upload' && (
        <UploadPage
          onResult={(r) => {
            setResult(r);
            setPage('comparison');
          }}
        />
      )}
      {page === 'comparison' && result && <ComparisonPage result={result} />}
      {page === 'recommendation' && result && <RecommendationPage result={result} />}
          {page === 'review' && result && <ReviewPage result={result} />}
    </div>
  );
}