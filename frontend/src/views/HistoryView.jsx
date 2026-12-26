import React, { useState } from 'react';
import { FolderOpen, History, Search, Trash2 } from 'lucide-react';
import { formatDate } from '../api/client.js';

export default function HistoryView({ items, onLoadItem, onDeleteItem, onClearAll }) {
  const [query, setQuery] = useState('');

  const filtered = items.filter((item) => {
    const q = query.trim().toLowerCase();
    if (!q) return true;
    return (
      item.title.toLowerCase().includes(q) ||
      item.provider_used.toLowerCase().includes(q) ||
      (item.source_files || []).some((f) => f.toLowerCase().includes(q)) ||
      (item.user_question || '').toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Processing History</h1>
          <p className="mt-1 text-sm text-slate-500">
            Reopen past optimization sessions, inspect original vs optimized text, or copy saved prompts.
          </p>
        </div>

        {items.length > 0 && (
          <button type="button" className="btn-danger self-start" onClick={onClearAll}>
            <Trash2 className="h-3.5 w-3.5" />
            Clear All History
          </button>
        )}
      </div>

      {/* Search */}
      <div className="relative max-w-md">
        <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400" />
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search by title, filename, provider, or question..."
          className="input-field pl-9"
        />
      </div>

      {filtered.length === 0 ? (
        <div className="card px-6 py-14 text-center">
          <History className="mx-auto h-8 w-8 text-slate-300" />
          <p className="mt-3 text-sm font-medium text-slate-700">
            {items.length === 0 ? 'No saved sessions yet' : 'No sessions match your search'}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {items.length === 0
              ? 'Each optimization is automatically stored in local SQLite history.'
              : 'Try clearing the search query.'}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((item) => (
            <div key={item.id} className="card p-5 transition hover:border-slate-300">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-sm font-semibold text-slate-900 truncate">{item.title}</h3>
                    <span
                      className={`badge ${
                        item.used_fallback || item.provider_used === 'heuristic'
                          ? 'bg-amber-50 text-amber-700 border border-amber-200'
                          : 'bg-brand-50 text-brand-700 border border-brand-200'
                      }`}
                    >
                      {item.provider_used}
                      {item.used_fallback ? ' (fallback)' : ''}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500">
                    {formatDate(item.created_at)}
                    {item.source_files?.length > 0 && ` · Files: ${item.source_files.join(', ')}`}
                  </p>
                  <div className="flex flex-wrap items-center gap-4 pt-1 text-xs font-mono">
                    <span className="text-slate-600">
                      Orig: <strong>{item.original_tokens_est}</strong> est.
                    </span>
                    <span className="text-slate-800">
                      Opt: <strong>{item.optimized_tokens_est}</strong> est.
                    </span>
                    <span className="text-emerald-600 font-semibold">
                      Saved: {item.tokens_saved_est} ({item.savings_percent_est.toFixed(1)}% est.)
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    className="btn-secondary text-xs py-1.5"
                    onClick={() => onLoadItem(item)}
                  >
                    <FolderOpen className="h-3.5 w-3.5" />
                    Load Session
                  </button>
                  <button
                    type="button"
                    onClick={() => onDeleteItem(item.id)}
                    className="rounded-lg p-2 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
                    title="Delete session"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
