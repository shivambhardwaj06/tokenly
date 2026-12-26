import React, { useState } from 'react';
import { Check, Copy, Download, FileJson, Loader2, RefreshCw, Save } from 'lucide-react';
import StatusBanner from '../components/StatusBanner.jsx';

export default function GeneratedPromptView({
  promptFields,
  onChangeFields,
  generatedPrompt,
  onChangePrompt,
  promptMetrics,
  onGenerate,
  onSavePrompt,
  generating,
  saving,
  hasSessionId,
  onCopy,
}) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (!generatedPrompt.trim()) return;
    await onCopy(generatedPrompt);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const triggerDownload = (filename, content, mime) => {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleExportMarkdown = () => {
    if (!generatedPrompt.trim()) return;
    triggerDownload('tokenly-prompt.md', generatedPrompt, 'text/markdown;charset=utf-8');
  };

  const handleExportJSON = () => {
    if (!generatedPrompt.trim()) return;
    const payload = {
      generator: 'Tokenly',
      exported_at: new Date().toISOString(),
      estimated_metrics: promptMetrics || null,
      sections: {
        context: promptFields.context,
        extracted_information: promptFields.extractedInfo,
        user_question: promptFields.userQuestion,
        constraints: promptFields.constraints,
        expected_output_format: promptFields.expectedOutputFormat,
      },
      prompt: generatedPrompt,
    };
    triggerDownload(
      'tokenly-context.json',
      JSON.stringify(payload, null, 2),
      'application/json;charset=utf-8'
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Generated Prompt</h1>
          <p className="mt-1 text-sm text-slate-500">
            Structured 5-part prompt ready to edit and paste into ChatGPT, Google Gemini, or Qwen.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="btn-secondary"
            disabled={generating || !promptFields.extractedInfo.trim()}
            onClick={onGenerate}
          >
            {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
            Rebuild Prompt
          </button>
          {hasSessionId && (
            <button
              type="button"
              className="btn-secondary"
              disabled={saving || !generatedPrompt.trim()}
              onClick={onSavePrompt}
            >
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
              Save to History
            </button>
          )}
          <button
            type="button"
            className="btn-secondary"
            disabled={!generatedPrompt.trim()}
            onClick={handleExportMarkdown}
            title="Download as Markdown (.md)"
          >
            <Download className="h-4 w-4" />
            .md
          </button>
          <button
            type="button"
            className="btn-secondary"
            disabled={!generatedPrompt.trim()}
            onClick={handleExportJSON}
            title="Download structured JSON (.json)"
          >
            <FileJson className="h-4 w-4" />
            .json
          </button>
          <button
            type="button"
            className="btn-primary"
            disabled={!generatedPrompt.trim()}
            onClick={handleCopy}
          >
            {copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
            {copied ? 'Copied!' : 'Copy Prompt'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        {/* Structured Inputs */}
        <div className="card p-5 space-y-4 xl:col-span-5">
          <h2 className="text-sm font-semibold text-slate-900">Prompt Components</h2>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              1. Context
            </label>
            <textarea
              rows={2}
              value={promptFields.context}
              onChange={(e) => onChangeFields({ ...promptFields, context: e.target.value })}
              placeholder="Background on the screenshot, repo, language, or task..."
              className="input-field resize-y"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              2. Extracted Information
            </label>
            <textarea
              rows={5}
              value={promptFields.extractedInfo}
              onChange={(e) => onChangeFields({ ...promptFields, extractedInfo: e.target.value })}
              placeholder="Optimized extracted content appears here automatically..."
              className="input-field resize-y font-mono text-xs"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              3. User&apos;s Actual Question / Task
            </label>
            <textarea
              rows={3}
              value={promptFields.userQuestion}
              onChange={(e) => onChangeFields({ ...promptFields, userQuestion: e.target.value })}
              placeholder="e.g., Why is verify_token raising ExpiredSignatureError after refresh, and how should I fix it?"
              className="input-field resize-y"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              4. Relevant Constraints
            </label>
            <textarea
              rows={2}
              value={promptFields.constraints}
              onChange={(e) => onChangeFields({ ...promptFields, constraints: e.target.value })}
              placeholder="e.g., Do not change the function signature. Keep answer concise."
              className="input-field resize-y"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              5. Expected Output Format
            </label>
            <textarea
              rows={2}
              value={promptFields.expectedOutputFormat}
              onChange={(e) =>
                onChangeFields({ ...promptFields, expectedOutputFormat: e.target.value })
              }
              placeholder="e.g., Root cause in 2 sentences, followed by corrected Python code."
              className="input-field resize-y"
            />
          </div>
        </div>

        {/* Editable Final Prompt */}
        <div className="xl:col-span-7 space-y-4">
          <div className="card flex flex-col overflow-hidden h-full">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-slate-50 px-4 py-3">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                Final Editable Prompt
              </span>
              <div className="flex items-center gap-3 text-xs text-slate-500 font-mono">
                {promptMetrics ? (
                  <>
                    <span>~{promptMetrics.tokens_estimated} est. tokens</span>
                    <span>{promptMetrics.words} words</span>
                    <span>{promptMetrics.characters} chars</span>
                  </>
                ) : (
                  <span>{generatedPrompt.length} chars</span>
                )}
              </div>
            </div>

            <textarea
              value={generatedPrompt}
              onChange={(e) => onChangePrompt(e.target.value)}
              placeholder="Click 'Rebuild Prompt' after filling in the components on the left..."
              rows={24}
              className="w-full flex-1 resize-y bg-white p-4 font-mono text-xs leading-relaxed text-slate-900 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-brand-500/20"
            />
          </div>
        </div>
      </div>

      <StatusBanner tone="info" title="Tokenizer Note">
        Final prompt token count is an approximate estimate using <code className="font-mono">tiktoken</code>. Actual counts differ in ChatGPT, Google Gemini, and Qwen.
      </StatusBanner>
    </div>
  );
}
