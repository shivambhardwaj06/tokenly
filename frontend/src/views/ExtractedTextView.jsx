import React, { useState } from 'react';
import { ArrowRight, Columns, FileCode2, Loader2, RotateCcw, Sparkles } from 'lucide-react';
import StatusBanner from '../components/StatusBanner.jsx';

const SAMPLE_OCR_TEXT = `BUG REPORT - Auth Middleware   
BUG REPORT - Auth Middleware
===============================

Timestamp:   2026-12-26 14:32:09 UTC
Service:   api-gateway  v2.4.1
HTTP Status:   500 Internal Server Error


def verify_token(token: str) -> dict:
    if not token:
        raise ValueError("Missing bearer token")
    payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    return payload


Traceback (most recent call last):
  File "app/middleware/auth.py", line 42, in verify_token
    payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
jwt.exceptions.ExpiredSignatureError: Signature has expired

Notes:
- This happens intermittently   right after refresh   requests.
- This happens intermittently right after refresh requests.
- Retry limit is set to 3 with backoff 500ms.
- Docs reference: https://pyjwt.readthedocs.io/en/stable/`;

export default function ExtractedTextView({
  originalText,
  editedText,
  onChangeOriginal,
  onChangeEdited,
  onOptimize,
  onOpenSettings,
  optimizing,
  ocrWarnings,
}) {
  const [showCompare, setShowCompare] = useState(false);

  const loadSample = () => {
    onChangeOriginal(SAMPLE_OCR_TEXT);
    onChangeEdited(SAMPLE_OCR_TEXT);
  };

  const wordCount = editedText.trim() ? editedText.trim().split(/\s+/).length : 0;
  const lineCount = editedText ? editedText.split('\n').length : 0;
  const hasEdits = editedText !== originalText;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Extracted Text</h1>
          <p className="mt-1 text-sm text-slate-500">
            Review and fix OCR mistakes before optimization. Original text is preserved for comparison.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button type="button" className="btn-secondary" onClick={loadSample}>
            <FileCode2 className="h-4 w-4" />
            Load Sample
          </button>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => setShowCompare((v) => !v)}
          >
            <Columns className="h-4 w-4" />
            {showCompare ? 'Single Editor' : 'Compare Original'}
          </button>
          <button
            type="button"
            className="btn-primary"
            disabled={optimizing || !editedText.trim()}
            onClick={onOptimize}
          >
            {optimizing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {optimizing ? 'Optimizing…' : 'Optimize Text'}
          </button>
        </div>
      </div>

      {ocrWarnings?.length > 0 && (
        <StatusBanner tone="warning" title="OCR extraction notes">
          <ul className="list-disc pl-4 space-y-0.5">
            {ocrWarnings.map((w, idx) => (
              <li key={idx}>{w}</li>
            ))}
          </ul>
        </StatusBanner>
      )}

      <div className={`grid gap-4 ${showCompare ? 'grid-cols-1 lg:grid-cols-2' : 'grid-cols-1'}`}>
        {showCompare && (
          <div className="card flex flex-col overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50 px-4 py-2.5">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Original Extracted Text (Baseline)
              </span>
              <span className="text-xs text-slate-400">
                {originalText.length.toLocaleString()} chars
              </span>
            </div>
            <textarea
              value={originalText}
              onChange={(e) => onChangeOriginal(e.target.value)}
              placeholder="Original OCR output appears here..."
              rows={18}
              className="w-full flex-1 resize-y bg-slate-50/40 p-4 font-mono text-xs leading-relaxed text-slate-700 focus:outline-none"
            />
          </div>
        )}

        <div className="card flex flex-col overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-white px-4 py-2.5">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                Editable Text Editor
              </span>
              {hasEdits && (
                <span className="badge bg-brand-50 text-brand-700">Modified</span>
              )}
            </div>
            <div className="flex items-center gap-3 text-xs text-slate-500">
              <span>{editedText.length.toLocaleString()} chars</span>
              <span>{wordCount.toLocaleString()} words</span>
              <span>{lineCount.toLocaleString()} lines</span>
              {hasEdits && (
                <button
                  type="button"
                  onClick={() => onChangeEdited(originalText)}
                  className="inline-flex items-center gap-1 font-medium text-slate-600 hover:text-slate-900"
                >
                  <RotateCcw className="h-3 w-3" />
                  Revert
                </button>
              )}
            </div>
          </div>

          <textarea
            value={editedText}
            onChange={(e) => {
              const val = e.target.value;
              if (!originalText) onChangeOriginal(val);
              onChangeEdited(val);
            }}
            placeholder="Run OCR from Upload Files, paste screenshot text directly, or click 'Load Sample' to try Tokenly immediately..."
            rows={18}
            className="w-full flex-1 resize-y bg-white p-4 font-mono text-xs leading-relaxed text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-brand-500/20"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
        <span>
          Tip: You can customize cleaning rules, LLM provider, and explicit summarization before optimizing.
        </span>
        <button
          type="button"
          onClick={onOpenSettings}
          className="inline-flex items-center gap-1 font-medium text-brand-600 hover:text-brand-700"
        >
          Optimization Settings
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
