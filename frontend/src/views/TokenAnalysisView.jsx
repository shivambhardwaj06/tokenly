import React from 'react';
import { ArrowRight, Calculator, CheckCircle2, Info, Sparkles } from 'lucide-react';
import StatCard from '../components/StatCard.jsx';
import StatusBanner from '../components/StatusBanner.jsx';

export default function TokenAnalysisView({
  originalText,
  optimizedText,
  tokenAnalysis,
  optimizationMeta,
  onNavigatePrompt,
}) {
  if (!tokenAnalysis) {
    return (
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Token Usage Analysis
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Compare original and optimized approximate token counts using tiktoken.
          </p>
        </div>

        <div className="card px-6 py-14 text-center">
          <Calculator className="mx-auto h-8 w-8 text-slate-300" />
          <p className="mt-3 text-sm font-medium text-slate-700">No analysis available yet</p>
          <p className="mt-1 text-xs text-slate-500">
            Extract or enter text and click <strong>Optimize Text</strong> to compute token savings.
          </p>
        </div>
      </div>
    );
  }

  const orig = tokenAnalysis.original;
  const opt = tokenAnalysis.optimized;
  const saved = tokenAnalysis.tokens_saved_estimated;
  const pct = tokenAnalysis.savings_percent_estimated;
  const maxTokens = Math.max(1, orig.tokens_estimated, opt.tokens_estimated);
  const origBar = Math.round((orig.tokens_estimated / maxTokens) * 100);
  const optBar = Math.round((opt.tokens_estimated / maxTokens) * 100);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Token Usage Analysis
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Estimated comparison using <code className="font-mono text-xs">{tokenAnalysis.encoding}</code> (tiktoken).
          </p>
        </div>
        <button type="button" className="btn-primary self-start" onClick={onNavigatePrompt}>
          <Sparkles className="h-4 w-4" />
          Open Generated Prompt
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>

      {/* Explicit cross-tokenizer disclaimer */}
      <StatusBanner tone="info" title="Approximate Estimates Only">
        {tokenAnalysis.disclaimer}
      </StatusBanner>

      {/* Engine / Fallback metadata */}
      {optimizationMeta && (
        <div className="space-y-2">
          {optimizationMeta.used_fallback && (
            <StatusBanner tone="warning" title="Fallback cleaner was used">
              Requested <strong>{optimizationMeta.provider_requested}</strong>, ran{' '}
              <strong>{optimizationMeta.provider_used}</strong> ({optimizationMeta.model_used}).
            </StatusBanner>
          )}
          {optimizationMeta.warnings?.length > 0 && (
            <StatusBanner tone="warning" title="Verification notes">
              <ul className="list-disc pl-4 space-y-0.5">
                {optimizationMeta.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </StatusBanner>
          )}
        </div>
      )}

      {/* Key Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Original Tokens (Est.)"
          value={orig.tokens_estimated.toLocaleString()}
          subtext={`${orig.words.toLocaleString()} words · ${orig.characters.toLocaleString()} chars`}
          accent="slate"
        />
        <StatCard
          label="Optimized Tokens (Est.)"
          value={opt.tokens_estimated.toLocaleString()}
          subtext={`${opt.words.toLocaleString()} words · ${opt.characters.toLocaleString()} chars`}
          accent="brand"
        />
        <StatCard
          label="Tokens Saved (Est.)"
          value={`${saved >= 0 ? saved.toLocaleString() : saved.toLocaleString()}`}
          subtext={`${tokenAnalysis.characters_saved.toLocaleString()} chars · ${tokenAnalysis.words_saved.toLocaleString()} words`}
          accent={saved >= 0 ? 'emerald' : 'amber'}
        />
        <StatCard
          label="Token Savings (Est.)"
          value={`${pct.toFixed(1)}%`}
          subtext={optimizationMeta ? `Via ${optimizationMeta.provider_used}` : 'Approximate savings'}
          accent={pct >= 0 ? 'emerald' : 'amber'}
        />
      </div>

      {/* Visual comparison & formula */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-2 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Visual Token Comparison (Est.)</h2>
          <div className="space-y-4">
            <div>
              <div className="flex justify-between text-xs mb-1.5">
                <span className="font-medium text-slate-700">Original Extracted Text</span>
                <span className="font-mono text-slate-600">{orig.tokens_estimated} est. tokens</span>
              </div>
              <div className="h-3.5 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full rounded-full bg-slate-400 transition-all duration-300"
                  style={{ width: `${origBar}%` }}
                />
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs mb-1.5">
                <span className="font-medium text-slate-700">Optimized Text</span>
                <span className="font-mono text-brand-700 font-semibold">
                  {opt.tokens_estimated} est. tokens
                </span>
              </div>
              <div className="h-3.5 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full rounded-full bg-brand-600 transition-all duration-300"
                  style={{ width: `${optBar}%` }}
                />
              </div>
            </div>
          </div>

          <div className="rounded-lg bg-slate-50 border border-slate-200 px-3.5 py-2.5 text-xs text-slate-600 flex items-start gap-2">
            <Info className="h-3.5 w-3.5 mt-0.5 shrink-0 text-slate-400" />
            <div>
              <span className="font-medium text-slate-800">Formula: </span>
              <code className="font-mono">{tokenAnalysis.formula}</code>
              <p className="mt-1 font-mono text-[11px] text-slate-500">
                (({orig.tokens_estimated} - {opt.tokens_estimated}) / {Math.max(orig.tokens_estimated, 1)}) × 100 = {pct.toFixed(2)}%
              </p>
            </div>
          </div>
        </div>

        <div className="card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900">Changes Applied</h2>
          <ul className="space-y-2 text-xs text-slate-600">
            {(optimizationMeta?.changes_applied || ['Metrics computed live via tiktoken.']).map((c, idx) => (
              <li key={idx} className="flex items-start gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 mt-0.5 shrink-0 text-emerald-500" />
                <span>{c}</span>
              </li>
            ))}
          </ul>
          {optimizationMeta?.duration_ms != null && (
            <p className="pt-2 border-t border-slate-100 text-[11px] text-slate-400">
              Completed in {optimizationMeta.duration_ms} ms
            </p>
          )}
        </div>
      </div>

      {/* Detailed side-by-side text comparison */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-4 py-2.5 text-xs">
            <span className="font-semibold uppercase tracking-wide text-slate-500">Original Text</span>
            <span className="text-slate-500">{orig.lines} lines · {orig.words} words</span>
          </div>
          <pre className="max-h-80 overflow-auto p-4 font-mono text-xs leading-relaxed text-slate-600 whitespace-pre-wrap break-words">
            {originalText || '—'}
          </pre>
        </div>

        <div className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 bg-brand-50/40 px-4 py-2.5 text-xs">
            <span className="font-semibold uppercase tracking-wide text-brand-700">Optimized Text</span>
            <span className="text-brand-700">{opt.lines} lines · {opt.words} words</span>
          </div>
          <pre className="max-h-80 overflow-auto p-4 font-mono text-xs leading-relaxed text-slate-900 whitespace-pre-wrap break-words">
            {optimizedText || '—'}
          </pre>
        </div>
      </div>
    </div>
  );
}
