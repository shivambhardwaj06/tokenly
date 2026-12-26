import React from 'react';
import {
  LayoutDashboard,
  Upload,
  FileText,
  SlidersHorizontal,
  BarChart3,
  Sparkles,
  History,
  Menu,
  X,
  LogOut,
  Trash2,
  ArrowLeft,
} from 'lucide-react';

export const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'upload', label: 'Upload Files', icon: Upload },
  { id: 'extracted', label: 'Extracted Text', icon: FileText },
  { id: 'settings', label: 'Optimization Settings', icon: SlidersHorizontal },
  { id: 'tokens', label: 'Token Usage Analysis', icon: BarChart3 },
  { id: 'prompt', label: 'Generated Prompt', icon: Sparkles },
  { id: 'history', label: 'Processing History', icon: History },
];

export default function Sidebar({
  activeView,
  onSelect,
  mobileOpen,
  setMobileOpen,
  health,
  user,
  onLogout,
  onDeleteAccount,
  onCloseWorkspace,
  variant = 'desktop',
}) {
  const ocrOk = health?.ocr_engine?.installed;
  const providers = health?.providers || [];
  const defaultProv = providers.find((p) => p.id === health?.default_provider);
  const activeLLM =
    (defaultProv && defaultProv.kind !== 'heuristic' && defaultProv.available
      ? defaultProv
      : providers.find((p) => p.kind !== 'heuristic' && p.available)) || null;
  const aiLabelMap = {
    local_qwen: 'Qwen2.5-7B',
    nvidia_nim: 'NVIDIA NIM',
    gemini: 'Gemini API',
    openai: 'OpenAI API',
    huggingface: 'HF Inference',
  };
  const aiBadgeText = health
    ? activeLLM
      ? aiLabelMap[activeLLM.id] || activeLLM.id
      : 'Rule-Based'
    : '—';

  const content = (
    <div className="flex h-full flex-col bg-white border-r border-slate-200/80 text-slate-900">
      <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
        <button
          type="button"
          onClick={() => {
            setMobileOpen(false);
            onCloseWorkspace?.();
          }}
          className="flex items-center gap-2.5 text-left group"
          title="Return to Tokenly canvas"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-full bg-[#0044D4] text-white font-extrabold text-sm transition group-hover:scale-105">
            +
          </span>
          <div>
            <p className="text-sm font-bold tracking-tight text-slate-900">Tokenly</p>
            <p className="text-[11px] text-slate-500">AI Context Studio</p>
          </div>
        </button>
        <button
          type="button"
          className="lg:hidden rounded-full p-1.5 text-slate-500 hover:bg-slate-100"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {onCloseWorkspace && (
        <div className="px-3 pt-3">
          <button
            type="button"
            onClick={() => {
              setMobileOpen(false);
              onCloseWorkspace();
            }}
            className="flex w-full items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Canvas
          </button>
        </div>
      )}

      <nav className="flex-1 space-y-1 px-3 py-4 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeView === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelect(item.id);
                setMobileOpen(false);
              }}
              className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
                isActive
                  ? 'bg-[#0044D4]/10 text-[#0044D4]'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              <Icon className={`h-4 w-4 shrink-0 ${isActive ? 'text-[#0044D4]' : 'text-slate-400'}`} />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-100 p-4 space-y-3 bg-slate-50/70">
        <div className="space-y-1.5 text-xs">
          <p className="text-[10px] font-semibold uppercase tracking-widest text-slate-400 mb-1">
            Engine Status
          </p>
          <div className="flex items-center justify-between">
            <span className="text-slate-600">API Backend</span>
            <span className={`inline-flex items-center gap-1.5 font-medium ${health ? 'text-emerald-600' : 'text-rose-600'}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${health ? 'bg-emerald-500' : 'bg-rose-500'}`} />
              {health ? 'Online' : 'Offline'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-600">OCR Engine</span>
            <span className={`font-medium ${ocrOk ? 'text-emerald-600' : 'text-sky-600'}`}>
              {health ? (ocrOk ? 'PaddleOCR' : 'Browser OCR') : '—'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-600">AI Engine</span>
            <span className={`font-medium ${activeLLM ? 'text-emerald-600' : 'text-amber-600'}`}>
              {aiBadgeText}
            </span>
          </div>
        </div>

        {user && (
          <div className="pt-3 border-t border-slate-200 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-slate-900">{user.full_name}</p>
                <p className="truncate text-[11px] text-slate-500">{user.email}</p>
              </div>
              <span className="badge bg-slate-200 text-slate-700 capitalize shrink-0">
                {user.role}
              </span>
            </div>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={onLogout}
                className="btn-secondary flex-1 py-1.5 text-xs"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
              <button
                type="button"
                onClick={onDeleteAccount}
                className="rounded-full border border-rose-200 bg-white p-1.5 text-rose-600 transition hover:bg-rose-50"
                title="Delete account & all my data"
                aria-label="Delete account"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );

  if (variant === 'desktop') {
    return (
      <aside className="hidden lg:flex lg:w-64 lg:flex-col shrink-0 h-full">
        {content}
      </aside>
    );
  }

  return (
    <>
      <button
        type="button"
        onClick={() => setMobileOpen(true)}
        className="lg:hidden inline-flex items-center justify-center rounded-full border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50"
        aria-label="Open navigation"
      >
        <Menu className="h-4 w-4" />
      </button>

      {mobileOpen && (
        <div className="fixed inset-0 z-[70] lg:hidden flex">
          <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 w-64 max-w-[82vw] h-full shadow-2xl">{content}</div>
        </div>
      )}
    </>
  );
}
