import type { AnalysisResult } from '../types';
import { mockResult } from '../mockData';

export default function UploadPage({ onResult }: { onResult: (r: AnalysisResult) => void }) {
  return (
    <div className='space-y-4'>
      <p className='text-sm text-gray-600'>
        Real file upload will connect when the backend API is ready. For now, use the demo data.
      </p>
      <div>
        <label className='block text-sm font-semibold'>BOQ file (.csv or .xlsx)</label>
        <input type='file' accept='.csv,.xlsx' disabled />
      </div>
      <div>
        <label className='block text-sm font-semibold'>Vendor quotations (2 or more)</label>
        <input type='file' multiple accept='.csv,.xlsx' disabled />
      </div>
      <button
        onClick={() => onResult(mockResult)}
        className='rounded bg-blue-700 px-4 py-2 text-white'
      >
        Use demo data
      </button>
    </div>
  );
}