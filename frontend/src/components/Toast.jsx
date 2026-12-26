import React from 'react';
import { CheckCircle2, AlertTriangle, X } from 'lucide-react';

export default function Toast({ toast, onClose }) {
  if (!toast) return null;
  const isError = toast.type === 'error';
  return (
    <div className="fixed bottom-5 right-5 z-[90] max-w-sm">
      <div
        className={`flex items-center gap-2.5 rounded-xl border px-4 py-3 text-sm shadow-lg ${
          isError
            ? 'bg-rose-600 border-rose-700 text-white'
            : 'bg-slate-900 border-slate-800 text-white'
        }`}
      >
        {isError ? (
          <AlertTriangle className="h-4 w-4 shrink-0 text-rose-200" />
        ) : (
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
        )}
        <span className="flex-1 text-xs font-medium leading-snug">{toast.message}</span>
        <button
          type="button"
          onClick={onClose}
          className="rounded p-0.5 opacity-70 hover:opacity-100"
          aria-label="Dismiss notification"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
