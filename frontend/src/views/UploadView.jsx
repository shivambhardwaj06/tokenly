import React, { useRef, useState } from 'react';
import {
  FileImage,
  FileText,
  Loader2,
  Play,
  Trash2,
  UploadCloud,
  CheckCircle2,
  AlertCircle,
} from 'lucide-react';
import StatusBanner from '../components/StatusBanner.jsx';
import { formatBytes, formatDate } from '../api/client.js';

const STATUS_BADGE = {
  uploaded: 'bg-slate-100 text-slate-700',
  processing: 'bg-brand-50 text-brand-700',
  completed: 'bg-emerald-50 text-emerald-700',
  partial: 'bg-amber-50 text-amber-700',
  warning: 'bg-amber-50 text-amber-700',
  failed: 'bg-rose-50 text-rose-700',
};

export default function UploadView({
  files,
  selectedFileIds,
  onToggleSelect,
  onUploadFiles,
  onDeleteFile,
  onRunOCR,
  uploading,
  ocrRunning,
  ocrProgress,
  ocrResults,
  health,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [preserveLayout, setPreserveLayout] = useState(true);
  const [preferPdfText, setPreferPdfText] = useState(true);

  const handleFiles = (fileList) => {
    if (!fileList || fileList.length === 0) return;
    onUploadFiles(Array.from(fileList));
  };

  const onDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    handleFiles(e.dataTransfer.files);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-900">Upload Files</h1>
          <p className="mt-1 text-sm text-slate-500">
            Upload one or more screenshots, scanned images, or PDFs (PNG, JPG, JPEG, PDF).
          </p>
        </div>
        <button
          type="button"
          className="btn-primary self-start"
          disabled={ocrRunning || selectedFileIds.length === 0}
          onClick={() => onRunOCR(selectedFileIds, { preserveLayout, preferPdfTextLayer: preferPdfText })}
        >
          {ocrRunning ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          {ocrRunning ? 'Extracting Text…' : `Extract Text (${selectedFileIds.length})`}
        </button>
      </div>

      {health && !health.ocr_engine?.installed && (
        <StatusBanner tone="info" title="Browser OCR enabled (Tesseract.js) + PDF extraction (PyMuPDF)">
          PNG, JPG, and JPEG images are extracted automatically right inside your browser using{' '}
          <strong>Tesseract.js</strong> — private, fast, and zero server RAM needed. PDFs with
          selectable text extract directly via PyMuPDF. Self-hosted GPU servers also support{' '}
          <code className="font-mono">PaddleOCR</code> via{' '}
          <code className="font-mono">backend/requirements-ml.txt</code>.
        </StatusBanner>
      )}

      {ocrRunning && ocrProgress && (
        <div className="card p-4 space-y-2">
          <div className="flex items-center justify-between text-xs font-medium text-slate-700">
            <span className="inline-flex items-center gap-2">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-[#0044D4]" />
              {ocrProgress.label}
            </span>
            <span className="font-mono text-[#0044D4]">{ocrProgress.percent}%</span>
          </div>
          <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full rounded-full bg-[#0044D4] transition-all duration-200"
              style={{ width: `${Math.max(4, ocrProgress.percent)}%` }}
            />
          </div>
        </div>
      )}

      {/* Drag & drop zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        onClick={() => inputRef.current?.click()}
        className={`cursor-pointer rounded-2xl border-2 border-dashed p-10 text-center transition ${
          dragging
            ? 'border-brand-500 bg-brand-50/60'
            : 'border-slate-300 bg-white hover:border-brand-400 hover:bg-slate-50/70'
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".png,.jpg,.jpeg,.pdf,image/png,image/jpeg,application/pdf"
          className="hidden"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = '';
          }}
        />
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
          {uploading ? <Loader2 className="h-6 w-6 animate-spin" /> : <UploadCloud className="h-6 w-6" />}
        </div>
        <p className="mt-4 text-sm font-medium text-slate-900">
          {uploading ? 'Validating and uploading files…' : 'Drag and drop files here, or click to browse'}
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Supports multiple PNG, JPG, JPEG, and PDF files (max {health?.max_upload_mb ?? 15} MB each).
        </p>
      </div>

      {/* Extraction Options */}
      <div className="card p-4 flex flex-wrap items-center gap-6 text-sm">
        <label className="inline-flex items-center gap-2 cursor-pointer text-slate-700">
          <input
            type="checkbox"
            checked={preserveLayout}
            onChange={(e) => setPreserveLayout(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
          />
          Preserve paragraph breaks &amp; code indentation
        </label>
        <label className="inline-flex items-center gap-2 cursor-pointer text-slate-700">
          <input
            type="checkbox"
            checked={preferPdfText}
            onChange={(e) => setPreferPdfText(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
          />
          Use PDF text layer when available (faster, zero OCR noise)
        </label>
      </div>

      {/* Uploaded Files List */}
      <div className="card overflow-hidden">
        <div className="flex items-center justify-between px-5 py-3.5 border-b border-slate-100">
          <h2 className="text-sm font-semibold text-slate-900">Uploaded Queue ({files.length})</h2>
          {files.length > 0 && (
            <span className="text-xs text-slate-500">
              Select files to include in OCR extraction
            </span>
          )}
        </div>

        {files.length === 0 ? (
          <div className="px-5 py-10 text-center text-sm text-slate-500">
            No files uploaded yet.
          </div>
        ) : (
          <ul className="divide-y divide-slate-100">
            {files.map((file) => {
              const checked = selectedFileIds.includes(file.file_id);
              const isPdf = file.extension === '.pdf';
              const badgeCls = STATUS_BADGE[file.status] || STATUS_BADGE.uploaded;
              return (
                <li
                  key={file.file_id}
                  className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 hover:bg-slate-50/70"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => onToggleSelect(file.file_id)}
                      className="h-4 w-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
                    />
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
                      {isPdf ? <FileText className="h-4 w-4" /> : <FileImage className="h-4 w-4" />}
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900">{file.filename}</p>
                      <p className="text-xs text-slate-500">
                        {formatBytes(file.size_bytes)}
                        {file.page_count ? ` · ${file.page_count} page${file.page_count > 1 ? 's' : ''}` : ''}
                        {' · '}
                        {formatDate(file.uploaded_at)}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2.5">
                    <span className={`badge capitalize ${badgeCls}`}>{file.status}</span>
                    <button
                      type="button"
                      onClick={() => onDeleteFile(file.file_id)}
                      className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600"
                      title="Delete file"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* Latest OCR Run Summary */}
      {ocrResults && ocrResults.length > 0 && (
        <div className="card p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-900">Latest Extraction Summary</h3>
          <div className="space-y-2.5">
            {ocrResults.map((res) => (
              <div
                key={res.file_id}
                className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-xs space-y-1"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 font-medium text-slate-900">
                    {res.status === 'completed' ? (
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                    ) : (
                      <AlertCircle className="h-3.5 w-3.5 text-amber-600" />
                    )}
                    {res.filename}
                  </span>
                  <span className="text-slate-500">
                    {res.engine_used} · {res.block_count} blocks · {res.duration_ms} ms
                    {res.avg_confidence != null ? ` · conf ${(res.avg_confidence * 100).toFixed(0)}%` : ''}
                  </span>
                </div>
                {res.warnings?.map((w, i) => (
                  <p key={i} className="text-amber-700">{w}</p>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
