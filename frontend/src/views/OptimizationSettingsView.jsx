import React from 'react';
import { CheckCircle2, Cpu, Loader2, ShieldCheck, Sparkles } from 'lucide-react';
import StatusBanner from '../components/StatusBanner.jsx';

export default function OptimizationSettingsView({
  providers,
  selectedProvider,
  onSelectProvider,
  options,
  onChangeOptions,
  allowFallback,
  onToggleFallback,
  saveToHistory,
  onToggleSaveToHistory,
  onOptimize,
  optimizing,
  hasText,
}) {
  const toggle = (key) => {
    onChangeOptions({ ...options, [key]: !options[key] });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">
            Optimization Settings
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Configure the AI provider, preservation rules, and output formatting.
          </p>
        </div>

        <button
          type="button"
          className="btn-primary self-start"
          disabled={optimizing || !hasText}
          onClick={onOptimize}
        >
          {optimizing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          {optimizing ? 'Optimizing…' : 'Run Optimization'}
        </button>
      </div>

      {/* Modular Providers */}
      <div className="card p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Optimization Engine</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Primary local model is Qwen2.5-7B-Instruct (Transformers). External APIs are optional.
            </p>
          </div>
          <Cpu className="h-4 w-4 text-slate-400" />
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {providers.map((p) => {
            const selected = selectedProvider === p.id;
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => onSelectProvider(p.id)}
                className={`flex flex-col items-start rounded-xl border p-4 text-left transition ${
                  selected
                    ? 'border-brand-500 bg-brand-50/40 ring-1 ring-brand-500'
                    : 'border-slate-200 bg-white hover:border-slate-300'
                }`}
              >
                <div className="flex w-full items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-900">{p.name}</span>
                  <span
                    className={`badge ${
                      p.available
                        ? 'bg-emerald-50 text-emerald-700'
                        : p.kind === 'external_api'
                        ? 'bg-slate-100 text-slate-600'
                        : 'bg-amber-50 text-amber-700'
                    }`}
                  >
                    {p.available ? 'Available' : p.kind === 'external_api' ? 'Key not set' : 'Needs setup'}
                  </span>
                </div>
                <p className="mt-1 font-mono text-[11px] text-slate-500">{p.model}</p>
                <p className="mt-2 text-xs text-slate-600 leading-relaxed">{p.notes}</p>
                {p.kind === 'external_api' && (
                  <p className="mt-2 text-[11px] font-medium text-amber-700">
                    Cloud privacy notice: sends extracted text to this third-party API.
                  </p>
                )}
              </button>
            );
          })}
        </div>

        <label className="flex items-start gap-2.5 pt-2 border-t border-slate-100 cursor-pointer">
          <input
            type="checkbox"
            checked={allowFallback}
            onChange={(e) => onToggleFallback(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
          />
          <span className="text-xs text-slate-700 leading-relaxed">
            <strong>Transparent fallback:</strong> If the selected LLM provider is unavailable (e.g.,
            weights not downloaded or VRAM insufficient), automatically run the lossless local
            rule-based cleaner and clearly label the result as fallback.
          </span>
        </label>

        <label className="flex items-start gap-2.5 pt-2 border-t border-slate-100 cursor-pointer">
          <input
            type="checkbox"
            checked={saveToHistory}
            onChange={(e) => onToggleSaveToHistory(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
          />
          <span className="text-xs text-slate-700 leading-relaxed">
            <strong>Save sessions to private history:</strong> Disable this when processing
            sensitive screenshots containing secrets, credentials, or personal data so text is
            never persisted in SQLite.
          </span>
        </label>
      </div>

      {/* Rules & Safety */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="card p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900">Cleaning Rules</h2>
          <div className="space-y-3 text-sm">
            {[
              {
                key: 'remove_extra_whitespace',
                title: 'Remove unnecessary whitespace',
                desc: 'Collapse excess blank lines, trailing spaces, and accidental OCR spacing.',
              },
              {
                key: 'remove_duplicates',
                title: 'Remove duplicated content',
                desc: 'Drop repeated headers, footers, and exact duplicate lines safely.',
              },
              {
                key: 'organize_structure',
                title: 'Organize unstructured text',
                desc: 'Structure fragments into clean blocks and fence detected code.',
              },
              {
                key: 'preserve_code_and_numbers',
                title: 'Strict preservation guardrails',
                desc: 'Warn if any numeric values, URLs, or code symbols disappear.',
              },
              {
                key: 'redact_secrets',
                title: 'Redact detected secrets (privacy)',
                desc: 'Replace likely API keys, JWTs, bearer tokens, and passwords with placeholders before optimization or saving.',
              },
            ].map((item) => (
              <label key={item.key} className="flex items-start gap-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(options[item.key])}
                  onChange={() => toggle(item.key)}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                />
                <div>
                  <p className="font-medium text-slate-900 leading-tight">{item.title}</p>
                  <p className="mt-0.5 text-xs text-slate-500">{item.desc}</p>
                </div>
              </label>
            ))}

            <div className="pt-3 border-t border-slate-100">
              <label className="flex items-start gap-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(options.summarize)}
                  onChange={() => toggle('summarize')}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-amber-600 focus:ring-amber-500"
                />
                <div>
                  <p className="font-medium text-slate-900 leading-tight">
                    Summarize content (explicit opt-in)
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Disabled by default so Tokenly never silently drops meaning-critical details.
                    Requires an active LLM.
                  </p>
                </div>
              </label>
            </div>
          </div>
        </div>

        <div className="card p-5 space-y-5">
          <h2 className="text-sm font-semibold text-slate-900">Formatting &amp; Target Model</h2>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">
              Optimization Style
            </label>
            <select
              value={options.output_style}
              onChange={(e) => onChangeOptions({ ...options, output_style: e.target.value })}
              className="input-field"
            >
              <option value="structured">Structured (balanced clarity + token efficiency)</option>
              <option value="compact">Compact (maximum token reduction)</option>
              <option value="technical">Technical (documentation &amp; code precision)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1.5">
              Destination AI Model
            </label>
            <select
              value={options.target_model}
              onChange={(e) => onChangeOptions({ ...options, target_model: e.target.value })}
              className="input-field"
            >
              <option value="generic">Generic / Any AI Model</option>
              <option value="chatgpt">ChatGPT (OpenAI)</option>
              <option value="gemini">Google Gemini</option>
              <option value="qwen">Qwen</option>
            </select>
          </div>

          <StatusBanner tone="info" title="Meaning-Preservation Promise">
            <span className="inline-flex items-start gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 mt-0.5 shrink-0" />
              Tokenly never silently removes code, errors, numbers, or facts, and keeps your
              original text intact for side-by-side comparison.
            </span>
          </StatusBanner>

          {!hasText && (
            <p className="text-xs text-amber-600 inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Add or extract text in Extracted Text before running optimization.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
