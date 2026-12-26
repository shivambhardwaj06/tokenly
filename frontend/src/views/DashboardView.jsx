import React, { useEffect, useState } from 'react';
import {
  ArrowRight,
  BarChart3,
  FileText,
  Layers,
  ShieldCheck,
  Sparkles,
  TrendingDown,
  Upload,
} from 'lucide-react';
import StatCard from '../components/StatCard.jsx';
import StatusBanner from '../components/StatusBanner.jsx';
import { api, formatDate } from '../api/client.js';

const PIPELINE_STEPS = [
  { step: '1', label: 'Upload', sub: 'PNG, JPG, PDF', target: 'upload' },
  { step: '2', label: 'PaddleOCR', sub: 'Extract & Review', target: 'extracted' },
  { step: '3', label: 'Optimize', sub: 'Qwen2.5-7B / Clean', target: 'settings' },
  { step: '4', label: 'Analyze', sub: 'tiktoken Estimate', target: 'tokens' },
  { step: '5', label: 'Prompt', sub: 'Copy to AI Model', target: 'prompt' },
];

export default function DashboardView({ dashboard, health, user, onNavigate, onLoadHistoryItem }) {
  const [adminOverview, setAdminOverview] = useState(null);

  useEffect(() => {
    let active = true;
    if (user?.role === 'admin') {
      api
        .getAdminOverview()
        .then((res) => {
          if (active) setAdminOverview(res);
        })
        .catch(() => {
          if (active) setAdminOverview(null);
        });
    } else {
      setAdminOverview(null);
    }
    return () => {
      active = false;
    };
  }, [user?.role, dashboard?.total_sessions]);

  const stats = dashboard || {
    total_sessions: 0,
    total_files_processed: 0,
    total_original_tokens_est: 0,
    total_optimized_tokens_est: 0,
    total_tokens_saved_est: 0,
    average_savings_percent: 0,
    recent_sessions: [],
  };

  const providers = health?.providers || [];
  const defaultProviderObj = providers.find((p) => p.id === health?.default_provider);
  const activeLLM =
    (defaultProviderObj && defaultProviderObj.kind !== 'heuristic' && defaultProviderObj.available
      ? defaultProviderObj
      : providers.find((p) => p.kind !== 'heuristic' && p.available)) || null;
  const ocrInstalled = health?.ocr_engine?.installed;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">
            Convert screenshots and documents into clean, token-efficient prompts.
          </p>
        </div>
        <button type="button" className="btn-primary self-start" onClick={() => onNavigate('upload')}>
          <Upload className="h-4 w-4" />
          Upload Files
        </button>
      </div>

      {/* Accurate Engine Readiness Banner */}
      {health && !activeLLM && (
        <StatusBanner tone="warning" title="No LLM provider configured — rule-based mode active">
          Optimization currently uses the lossless local rule-based cleaner. Configure local{' '}
          <strong>Qwen2.5-7B-Instruct</strong> or an optional cloud API provider in your server
          environment for AI rewriting and summarization.
        </StatusBanner>
      )}
      {health && activeLLM && (
        <StatusBanner tone="info" title={`Active AI Engine: ${activeLLM.name}`}>
          Model: <code className="font-mono">{activeLLM.model}</code>
          {' · '}
          OCR:{' '}
          <strong>
            {ocrInstalled ? 'PaddleOCR (server)' : 'Tesseract.js (in-browser) + PyMuPDF (PDFs)'}
          </strong>
        </StatusBanner>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Optimization Sessions"
          value={stats.total_sessions}
          subtext={`${stats.total_files_processed} file(s) referenced`}
          icon={Layers}
          accent="brand"
        />
        <StatCard
          label="Est. Tokens Processed"
          value={stats.total_original_tokens_est.toLocaleString()}
          subtext="Original baseline (tiktoken)"
          icon={FileText}
          accent="slate"
        />
        <StatCard
          label="Est. Tokens Saved"
          value={stats.total_tokens_saved_est.toLocaleString()}
          subtext={`Down to ${stats.total_optimized_tokens_est.toLocaleString()} est. tokens`}
          icon={TrendingDown}
          accent="emerald"
        />
        <StatCard
          label="Avg. Est. Savings"
          value={`${stats.average_savings_percent.toFixed(1)}%`}
          subtext="Approximate across sessions"
          icon={BarChart3}
          accent="amber"
        />
      </div>

      {/* Workflow Overview */}
      <div className="card p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-semibold text-slate-900">Tokenly Workflow</h2>
          <span className="text-xs text-slate-500">Click any step to jump there</span>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-5">
          {PIPELINE_STEPS.map((item, idx) => (
            <button
              key={item.step}
              type="button"
              onClick={() => onNavigate(item.target)}
              className="group relative flex flex-col items-start rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-left transition hover:border-brand-200 hover:bg-brand-50/50"
            >
              <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-white border border-slate-200 text-xs font-semibold text-brand-600 group-hover:border-brand-200">
                {item.step}
              </span>
              <span className="mt-2.5 text-sm font-medium text-slate-900">{item.label}</span>
              <span className="mt-0.5 text-xs text-slate-500">{item.sub}</span>
              {idx < PIPELINE_STEPS.length - 1 && (
                <ArrowRight className="hidden sm:block absolute -right-2.5 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-300 z-10 bg-white rounded-full" />
              )}
            </button>
          ))}
        </div>
      </div>

      {/* Recent Sessions */}
      <div className="card overflow-hidden">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <h2 className="text-sm font-semibold text-slate-900">Recent Processing Sessions</h2>
          <button
            type="button"
            onClick={() => onNavigate('history')}
            className="text-xs font-medium text-brand-600 hover:text-brand-700"
          >
            View all
          </button>
        </div>

        {stats.recent_sessions.length === 0 ? (
          <div className="px-5 py-10 text-center">
            <Sparkles className="mx-auto h-7 w-7 text-slate-300" />
            <p className="mt-2 text-sm font-medium text-slate-700">No sessions yet</p>
            <p className="mt-1 text-xs text-slate-500">
              Upload an image/PDF or load sample text in Extracted Text to run your first optimization.
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs font-medium uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">Session</th>
                  <th className="px-5 py-3">Engine</th>
                  <th className="px-5 py-3 text-right">Est. Original</th>
                  <th className="px-5 py-3 text-right">Est. Optimized</th>
                  <th className="px-5 py-3 text-right">Savings (Est.)</th>
                  <th className="px-5 py-3">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {stats.recent_sessions.map((session) => (
                  <tr
                    key={session.id}
                    onClick={() => onLoadHistoryItem(session.id)}
                    className="cursor-pointer transition hover:bg-slate-50"
                  >
                    <td className="px-5 py-3 font-medium text-slate-900 max-w-[240px] truncate">
                      {session.title}
                    </td>
                    <td className="px-5 py-3">
                      <span
                        className={`badge ${
                          session.used_fallback || session.provider_used === 'heuristic'
                            ? 'bg-amber-50 text-amber-700 border border-amber-200'
                            : 'bg-brand-50 text-brand-700 border border-brand-200'
                        }`}
                      >
                        {session.provider_used}
                        {session.used_fallback ? ' (fallback)' : ''}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-xs text-slate-600">
                      {session.original_tokens_est}
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-xs text-slate-900">
                      {session.optimized_tokens_est}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <span className="font-mono text-xs font-semibold text-emerald-600">
                        {session.savings_percent_est.toFixed(1)}%
                      </span>
                    </td>
                    <td className="px-5 py-3 text-xs text-slate-500">
                      {formatDate(session.created_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* RBAC Admin Aggregate Overview (never exposes private user text) */}
      {user?.role === 'admin' && adminOverview && (
        <div className="card p-5 border-[#0044D4]/20 bg-[#0044D4]/[0.03]">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[#0044D4]" />
              <h2 className="text-sm font-semibold text-slate-900">Admin Overview (Aggregate Only)</h2>
            </div>
            <span className="badge bg-[#0044D4]/10 text-[#0044D4]">RBAC Protected</span>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 text-sm">
            <div className="rounded-xl bg-white border border-slate-200 px-4 py-3">
              <p className="text-[11px] uppercase tracking-wide text-slate-500">Registered Users</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{adminOverview.total_users}</p>
            </div>
            <div className="rounded-xl bg-white border border-slate-200 px-4 py-3">
              <p className="text-[11px] uppercase tracking-wide text-slate-500">Stored Uploads</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{adminOverview.total_uploaded_files}</p>
            </div>
            <div className="rounded-xl bg-white border border-slate-200 px-4 py-3">
              <p className="text-[11px] uppercase tracking-wide text-slate-500">Total Sessions</p>
              <p className="mt-1 text-xl font-bold text-slate-900">{adminOverview.total_optimization_sessions}</p>
            </div>
          </div>
          <p className="mt-2.5 text-[11px] text-slate-500">{adminOverview.note}</p>
        </div>
      )}

      <p className="text-xs text-slate-400">
        Disclaimer: All token figures are approximate estimates computed with <code className="font-mono">tiktoken</code>. Actual token counts differ across ChatGPT, Google Gemini, and Qwen tokenizers.
      </p>
    </div>
  );
}
