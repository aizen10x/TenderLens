import { useState } from 'react';
import type { USP1AnalysisResult } from '../types';

type Message = {
  role: 'user' | 'assistant';
  content: string;
  tools?: { tool: string; status: string }[];
};

type AIChatPageProps = {
  analysisContext: USP1AnalysisResult | null;
};

const API_URL = 'http://127.0.0.1:8000/api/chat';

export default function AIChatPage({ analysisContext }: AIChatPageProps) {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: 'assistant',
      content: analysisContext
        ? 'Hello! I am TenderLens AI. Your current tender analysis is connected. Ask me about vendors, bid comparison, specification gaps, recommendations, or Fix-to-Win.'
        : 'Hello! I am TenderLens AI. Upload or restore a tender analysis to let me answer questions about its actual results.',
    },
  ]);

  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function sendMessage() {
    const message = input.trim();

    if (!message || loading) return;

    setMessages((previous) => [
      ...previous,
      { role: 'user', content: message },
    ]);

    setInput('');
    setError('');
    setLoading(true);

    try {
      const response = await fetch(API_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message,
          analysis_context: analysisContext,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || 'AI assistant request failed.');
      }

      setMessages((previous) => [
        ...previous,
        {
          role: 'assistant',
          content: data.answer || 'No response received.',
          tools: data.tools_executed || [],
        },
      ]);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to connect to AI assistant.',
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
      <div className="mb-4 border-b border-gray-200 pb-4">
        <h2 className="text-xl font-bold text-gray-800">TenderLens AI Assistant</h2>
        <p className="mt-1 text-sm text-gray-500">
          Powered by local Qwen3 and TenderLens MCP tools.
        </p>
        <p className="mt-2 text-xs font-medium">
          {analysisContext
            ? `Connected to analysis: ${analysisContext.analysis_id}`
            : 'No active tender analysis connected.'}
        </p>
      </div>

      <div className="mb-4 flex min-h-80 max-h-[500px] flex-col gap-3 overflow-y-auto rounded-lg bg-gray-50 p-3">
        {messages.map((message, index) => (
          <div
            key={index}
            className={`max-w-[90%] whitespace-pre-wrap rounded-lg p-3 text-sm ${
              message.role === 'user'
                ? 'self-end bg-blue-700 text-white'
                : 'self-start border border-gray-200 bg-white text-gray-800'
            }`}
          >
            <p>{message.content}</p>

            {message.tools && message.tools.length > 0 && (
              <div className="mt-3 border-t border-gray-200 pt-2 text-xs text-gray-500">
                <p className="mb-1 font-semibold">Tools executed</p>
                {message.tools.map((tool, toolIndex) => (
                  <p key={toolIndex}>
                    {tool.tool}: {tool.status}
                  </p>
                ))}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <p className="self-start rounded-lg bg-white p-3 text-sm text-gray-500">
            TenderLens AI is thinking...
          </p>
        )}
      </div>

      {error && (
        <p className="mb-3 rounded bg-red-50 p-3 text-sm text-red-700">
          {error}
        </p>
      )}

      <div className="flex gap-2">
        <textarea
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && !event.shiftKey) {
              event.preventDefault();
              void sendMessage();
            }
          }}
          placeholder="Ask TenderLens about your bids..."
          rows={2}
          disabled={loading}
          className="min-w-0 flex-1 resize-y rounded-lg border border-gray-300 p-3 text-sm outline-none focus:border-blue-600 disabled:bg-gray-100"
        />

        <button
          onClick={() => void sendMessage()}
          disabled={loading || !input.trim()}
          className="self-end rounded-lg bg-blue-700 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? 'Thinking...' : 'Send'}
        </button>
      </div>

      <p className="mt-2 text-xs text-gray-400">
        Press Enter to send | Shift + Enter for a new line
      </p>
    </section>
  );
}