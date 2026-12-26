import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Moon, RefreshCw, Sun, UploadCloud, X } from 'lucide-react';
import { api, setUnauthorizedHandler } from './api/client.js';
import { runBrowserOCR } from './utils/browserOcr.js';
import ParticleField from './components/ParticleField.jsx';
import ReactiveHeadline from './components/ReactiveHeadline.jsx';
import Sidebar, { NAV_ITEMS } from './components/Sidebar.jsx';
import Toast from './components/Toast.jsx';
import AuthView from './views/AuthView.jsx';
import DashboardView from './views/DashboardView.jsx';
import UploadView from './views/UploadView.jsx';
import ExtractedTextView from './views/ExtractedTextView.jsx';
import OptimizationSettingsView from './views/OptimizationSettingsView.jsx';
import TokenAnalysisView from './views/TokenAnalysisView.jsx';
import GeneratedPromptView from './views/GeneratedPromptView.jsx';
import HistoryView from './views/HistoryView.jsx';

const DEFAULT_OPTIONS = {
  remove_extra_whitespace: true,
  remove_duplicates: true,
  organize_structure: true,
  preserve_code_and_numbers: true,
  summarize: false,
  redact_secrets: false,
  output_style: 'structured',
  target_model: 'generic',
};

const EMPTY_PROMPT_FIELDS = {
  context: '',
  extractedInfo: '',
  userQuestion: '',
  constraints: '',
  expectedOutputFormat: '',
};

export default function App() {
  // Dual theme: 'cobalt' (#0044D4) | 'dark' (#121212)
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem('tokenly_theme') === 'dark' ? 'dark' : 'cobalt';
    } catch {
      return 'cobalt';
    }
  });

  const [workspaceOpen, setWorkspaceOpen] = useState(false);
  const [heroDragging, setHeroDragging] = useState(false);
  const [pendingFiles, setPendingFiles] = useState([]);
  const headlineRef = useRef(null);
  const dragDepthRef = useRef(0);

  const [activeView, setActiveView] = useState('dashboard');
  const [mobileOpen, setMobileOpen] = useState(false);

  // Auth state
  const [currentUser, setCurrentUser] = useState(null);

  // System state: 'checking' | 'online' | 'waking' | 'offline'
  const [backendStatus, setBackendStatus] = useState('checking');
  const [health, setHealth] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [providers, setProviders] = useState([]);
  const [toast, setToast] = useState(null);
  const toastTimerRef = useRef(null);

  // Files & OCR state
  const [files, setFiles] = useState([]);
  const [selectedFileIds, setSelectedFileIds] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [ocrRunning, setOcrRunning] = useState(false);
  const [ocrProgress, setOcrProgress] = useState(null);
  const [ocrResults, setOcrResults] = useState([]);
  const [ocrWarnings, setOcrWarnings] = useState([]);
  // Keep in-memory File objects mapped by file_id so browser OCR (Tesseract.js) can process images privately
  const localFilesRef = useRef(new Map());

  // Text & Optimization state
  const [originalText, setOriginalText] = useState('');
  const [editedText, setEditedText] = useState('');
  const [optimizedText, setOptimizedText] = useState('');
  const [selectedProvider, setSelectedProvider] = useState('');
  const userPickedProviderRef = useRef(false);
  const [allowFallback, setAllowFallback] = useState(true);
  const [saveToHistory, setSaveToHistory] = useState(true);
  const [options, setOptions] = useState(DEFAULT_OPTIONS);
  const [optimizing, setOptimizing] = useState(false);
  const [tokenAnalysis, setTokenAnalysis] = useState(null);
  const [optimizationMeta, setOptimizationMeta] = useState(null);
  const [activeSessionId, setActiveSessionId] = useState(null);

  // Prompt state
  const [promptFields, setPromptFields] = useState(EMPTY_PROMPT_FIELDS);
  const [generatedPrompt, setGeneratedPrompt] = useState('');
  const [promptMetrics, setPromptMetrics] = useState(null);
  const [generatingPrompt, setGeneratingPrompt] = useState(false);
  const [savingPrompt, setSavingPrompt] = useState(false);

  // History state
  const [historyItems, setHistoryItems] = useState([]);

  // Sync theme attribute to <html> for smooth global background transition
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('tokenly_theme', theme);
    } catch {
      // ignore storage quota issues
    }
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'cobalt' ? 'dark' : 'cobalt'));
  }, []);

  const showToast = useCallback((message, type = 'success') => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToast({ message, type });
    toastTimerRef.current = setTimeout(() => {
      setToast(null);
      toastTimerRef.current = null;
    }, 3800);
  }, []);

  // Wipe ALL private workspace data from memory on logout, account deletion, or 401
  const clearWorkspaceState = useCallback(() => {
    setCurrentUser(null);
    setDashboard(null);
    setFiles([]);
    setSelectedFileIds([]);
    localFilesRef.current.clear();
    setOcrProgress(null);
    setOcrResults([]);
    setOcrWarnings([]);
    setOriginalText('');
    setEditedText('');
    setOptimizedText('');
    setTokenAnalysis(null);
    setOptimizationMeta(null);
    setActiveSessionId(null);
    setPromptFields(EMPTY_PROMPT_FIELDS);
    setGeneratedPrompt('');
    setPromptMetrics(null);
    setHistoryItems([]);
    userPickedProviderRef.current = false;
    setSelectedProvider(health?.default_provider || '');
    setActiveView('dashboard');
  }, [health?.default_provider]);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearWorkspaceState();
      showToast('Session expired. Please sign in again.', 'error');
    });
  }, [clearWorkspaceState, showToast]);

  const loadUserWorkspace = useCallback(async () => {
    try {
      const [h, d, f, hist] = await Promise.all([
        api.getHealth(),
        api.getDashboard(),
        api.listFiles(),
        api.listHistory(50),
      ]);
      setHealth(h);
      setProviders(h.providers || []);
      setDashboard(d);
      setFiles(f || []);
      setHistoryItems(hist.items || []);
      if (h.default_provider && !userPickedProviderRef.current) {
        setSelectedProvider(h.default_provider);
      }
    } catch (err) {
      showToast(err.message, 'error');
    }
  }, [showToast]);

  // Health + session check with automatic cold-start retry (no false "Backend offline" flash!)
  const probeBackend = useCallback(
    async ({ retryOnce = true } = {}) => {
      setBackendStatus((prev) => (prev === 'online' ? 'online' : 'checking'));
      const wakingTimer = setTimeout(() => {
        setBackendStatus((prev) => (prev === 'checking' ? 'waking' : prev));
      }, 1800);

      try {
        const [healthRes, sessionRes] = await Promise.all([
          api.getHealth(40000),
          api.getSession(40000),
        ]);
        clearTimeout(wakingTimer);
        setHealth(healthRes);
        setProviders(healthRes.providers || []);
        if (healthRes.default_provider && !userPickedProviderRef.current) {
          setSelectedProvider(healthRes.default_provider);
        }
        setBackendStatus('online');
        if (sessionRes?.authenticated && sessionRes.user) {
          setCurrentUser(sessionRes.user);
          await loadUserWorkspace();
        } else {
          setCurrentUser(null);
        }
        return true;
      } catch {
        clearTimeout(wakingTimer);
        if (retryOnce) {
          setBackendStatus('waking');
          await new Promise((resolve) => setTimeout(resolve, 2500));
          return probeBackend({ retryOnce: false });
        }
        setHealth(null);
        setBackendStatus('offline');
        return false;
      }
    },
    [loadUserWorkspace]
  );

  useEffect(() => {
    probeBackend({ retryOnce: true });
    return () => {
      if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    };
  }, [probeBackend]);

  // Close workspace overlay with Escape key
  useEffect(() => {
    if (!workspaceOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        setWorkspaceOpen(false);
        setMobileOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [workspaceOpen]);

  const handleUploadFiles = useCallback(
    async (fileList) => {
      if (!fileList || fileList.length === 0) return;
      setUploading(true);
      try {
        const res = await api.uploadFiles(fileList);
        const uploaded = res.files || [];
        // Pair each uploaded metadata record with its original local File object for browser OCR
        uploaded.forEach((info, idx) => {
          const localFile = fileList[idx];
          if (localFile) {
            localFilesRef.current.set(info.file_id, localFile);
          }
        });
        setFiles((prev) => [...uploaded, ...prev]);
        setSelectedFileIds((prev) => [...new Set([...uploaded.map((u) => u.file_id), ...prev])]);
        showToast(`Uploaded ${uploaded.length} file(s).`);
      } catch (err) {
        showToast(err.message, 'error');
      } finally {
        setUploading(false);
      }
    },
    [showToast]
  );

  // Process queued drag-and-drop files immediately after signing in
  const flushPendingFiles = useCallback(
    async (filesToProcess) => {
      if (!filesToProcess?.length) return;
      setActiveView('upload');
      setPendingFiles([]);
      await handleUploadFiles(filesToProcess);
    },
    [handleUploadFiles]
  );

  const handleLogin = async (creds) => {
    const res = await api.login(creds);
    setCurrentUser(res.user);
    await loadUserWorkspace();
    showToast(`Welcome back, ${res.user.full_name}.`);
    if (pendingFiles.length > 0) {
      await flushPendingFiles(pendingFiles);
    }
  };

  const handleRegister = async (payload) => {
    const res = await api.register(payload);
    setCurrentUser(res.user);
    await loadUserWorkspace();
    showToast(`Account created. Welcome, ${res.user.full_name}!`);
    if (pendingFiles.length > 0) {
      await flushPendingFiles(pendingFiles);
    }
  };

  const handleLogout = async () => {
    try {
      await api.logout();
    } catch {
      // Clear local state regardless of network hiccup
    }
    clearWorkspaceState();
    setWorkspaceOpen(false);
    showToast('Signed out and cleared local session data.');
  };

  const handleDeleteAccount = async () => {
    const ok = window.confirm(
      'Permanently delete your account, all uploaded files, and all saved history? This cannot be undone.'
    );
    if (!ok) return;
    try {
      await api.deleteAccount();
      clearWorkspaceState();
      setWorkspaceOpen(false);
      showToast('Account and all associated data permanently deleted.');
    } catch (err) {
      showToast(err.message, 'error');
    }
  };

  const refreshSystem = useCallback(async () => {
    if (!currentUser) return;
    await loadUserWorkspace();
  }, [currentUser, loadUserWorkspace]);

  const handleToggleSelectFile = (fileId) => {
    setSelectedFileIds((prev) =>
      prev.includes(fileId) ? prev.filter((id) => id !== fileId) : [...prev, fileId]
    );
  };

  const handleDeleteFile = async (fileId) => {
    try {
      await api.deleteFile(fileId);
      localFilesRef.current.delete(fileId);
      setFiles((prev) => prev.filter((f) => f.file_id !== fileId));
      setSelectedFileIds((prev) => prev.filter((id) => id !== fileId));
      showToast('File removed.');
    } catch (err) {
      showToast(err.message, 'error');
    }
  };

  const handleRunOCR = async (fileIds, opts) => {
    setOcrRunning(true);
    setOcrProgress(null);
    setOcrWarnings([]);
    try {
      const res = await api.runOCR(fileIds, opts);
      const updatedResults = [...(res.results || [])];
      const nextWarnings = [];
      let usedBrowserOcr = false;

      // For any image where server PaddleOCR is unavailable, fall back seamlessly to private in-browser Tesseract.js
      for (let i = 0; i < updatedResults.length; i++) {
        const item = updatedResults[i];
        const isImage = /\.(png|jpe?g)$/i.test(item.filename || '');
        const serverUnavailable = (item.engine_used || '').toLowerCase().includes('unavailable');

        if (isImage && serverUnavailable && !item.extracted_text?.trim()) {
          const localFile = localFilesRef.current.get(item.file_id);
          if (localFile) {
            usedBrowserOcr = true;
            setOcrProgress({
              label: `Running browser OCR on ${item.filename}…`,
              percent: 5,
            });
            const browserRes = await runBrowserOCR(localFile, {
              onProgress: (percent, phase) => {
                setOcrProgress({
                  label: `${phase} — ${item.filename}`,
                  percent,
                });
              },
            });
            updatedResults[i] = {
              ...item,
              ...browserRes,
            };
            if (browserRes.warnings?.length) {
              nextWarnings.push(...browserRes.warnings);
            }
          } else {
            nextWarnings.push(
              `Please re-select "${item.filename}" to run in-browser OCR (local file handle clears on page refresh).`
            );
          }
        } else if (item.warnings?.length) {
          nextWarnings.push(...item.warnings);
        }
      }

      const combinedParts = [];
      for (const r of updatedResults) {
        if (r.extracted_text && r.extracted_text.trim()) {
          const header = updatedResults.length > 1 ? `=== ${r.filename} ===\n` : '';
          combinedParts.push(`${header}${r.extracted_text.trim()}`);
        }
      }
      const combinedText = combinedParts.join('\n\n');

      setOcrResults(updatedResults);
      setOcrWarnings(nextWarnings);

      const latestFiles = await api.listFiles();
      setFiles(latestFiles);

      if (combinedText.trim()) {
        setOriginalText(combinedText);
        setEditedText(combinedText);
        setActiveView('extracted');
        showToast(
          usedBrowserOcr
            ? 'Text extracted privately in your browser (Tesseract.js). Review before optimizing.'
            : 'Text extraction complete. Review and edit before optimizing.'
        );
      } else {
        setActiveView('extracted');
        showToast(
          'No text was extracted automatically. Check notes or paste text manually.',
          'error'
        );
      }
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      setOcrRunning(false);
      setOcrProgress(null);
    }
  };

  const buildPromptRequest = (extractedInfo) => ({
    context: promptFields.context,
    extracted_info: extractedInfo,
    user_question: promptFields.userQuestion,
    constraints: promptFields.constraints,
    expected_output_format: promptFields.expectedOutputFormat,
    target_model: options.target_model,
    session_id: activeSessionId || undefined,
  });

  const handleOptimize = async () => {
    const source = (editedText || originalText).trim();
    if (!source) {
      showToast('Please extract or enter text before optimizing.', 'error');
      return;
    }
    setOptimizing(true);
    try {
      const sourceFileNames = files
        .filter((f) => selectedFileIds.includes(f.file_id))
        .map((f) => f.filename);

      const res = await api.optimizeText({
        original_text: originalText || editedText,
        edited_text: editedText,
        provider: selectedProvider || health?.default_provider || undefined,
        options,
        allow_fallback: allowFallback,
        save_to_history: saveToHistory,
        source_files: sourceFileNames,
        user_question: promptFields.userQuestion,
        constraints: promptFields.constraints,
        expected_output_format: promptFields.expectedOutputFormat,
        context_summary: promptFields.context,
      });

      setOptimizedText(res.optimized_text);
      setTokenAnalysis(res.token_analysis);
      setOptimizationMeta({
        provider_requested: res.provider_requested,
        provider_used: res.provider_used,
        model_used: res.model_used,
        used_fallback: res.used_fallback,
        warnings: res.warnings,
        changes_applied: res.changes_applied,
        duration_ms: res.duration_ms,
      });
      setActiveSessionId(res.session_id || null);

      const nextFields = { ...promptFields, extractedInfo: res.optimized_text };
      setPromptFields(nextFields);
      const promptRes = await api.generatePrompt({
        context: nextFields.context,
        extracted_info: nextFields.extractedInfo,
        user_question: nextFields.userQuestion,
        constraints: nextFields.constraints,
        expected_output_format: nextFields.expectedOutputFormat,
        target_model: options.target_model,
        session_id: res.session_id || undefined,
      });
      setGeneratedPrompt(promptRes.prompt);
      setPromptMetrics(promptRes.token_metrics);

      if (saveToHistory) {
        const [d, hist] = await Promise.all([api.getDashboard(), api.listHistory(50)]);
        setDashboard(d);
        setHistoryItems(hist.items || []);
      }

      setActiveView('tokens');
      showToast(
        res.used_fallback
          ? `Optimized via fallback (${res.provider_used}). Est. savings: ${res.token_analysis.savings_percent_estimated.toFixed(1)}%.`
          : `Optimization complete! Est. savings: ${res.token_analysis.savings_percent_estimated.toFixed(1)}%.`
      );
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      setOptimizing(false);
    }
  };

  const handleGeneratePrompt = async () => {
    if (!promptFields.extractedInfo.trim()) {
      showToast('Extracted information is required to build a prompt.', 'error');
      return;
    }
    setGeneratingPrompt(true);
    try {
      const res = await api.generatePrompt(buildPromptRequest(promptFields.extractedInfo));
      setGeneratedPrompt(res.prompt);
      setPromptMetrics(res.token_metrics);
      showToast('Structured prompt updated.');
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      setGeneratingPrompt(false);
    }
  };

  const handleSavePrompt = async () => {
    if (!activeSessionId) return;
    setSavingPrompt(true);
    try {
      await api.updateHistoryItem(activeSessionId, {
        generated_prompt: generatedPrompt,
        user_question: promptFields.userQuestion,
      });
      const hist = await api.listHistory(50);
      setHistoryItems(hist.items || []);
      showToast('Saved prompt to history.');
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      setSavingPrompt(false);
    }
  };

  const handleCopyPrompt = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      showToast('Prompt copied to clipboard.');
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
      showToast('Prompt copied to clipboard.');
    }
  };

  const loadHistoryRecordIntoWorkspace = async (recordOrId) => {
    try {
      const rec =
        typeof recordOrId === 'string' ? await api.getHistoryItem(recordOrId) : recordOrId;
      setActiveSessionId(rec.id);
      setOriginalText(rec.original_text || '');
      setEditedText(rec.original_text || '');
      setOptimizedText(rec.optimized_text || '');
      setGeneratedPrompt(rec.generated_prompt || '');
      setPromptFields((prev) => ({
        ...prev,
        extractedInfo: rec.optimized_text || '',
        userQuestion: rec.user_question || '',
      }));
      setOptimizationMeta({
        provider_requested: rec.provider_used,
        provider_used: rec.provider_used,
        model_used: rec.model_used,
        used_fallback: rec.used_fallback,
        warnings: rec.notes || [],
        changes_applied: ['Loaded from processing history.'],
      });
      const analysis = await api.analyzeTokens(
        rec.original_text || '',
        rec.optimized_text || '',
        rec.encoding
      );
      setTokenAnalysis(analysis);
      setActiveView('tokens');
      showToast(`Loaded session "${rec.title}".`);
    } catch (err) {
      showToast(err.message, 'error');
    }
  };

  const handleDeleteHistoryItem = async (id) => {
    try {
      await api.deleteHistoryItem(id);
      if (activeSessionId === id) setActiveSessionId(null);
      const [d, hist] = await Promise.all([api.getDashboard(), api.listHistory(50)]);
      setDashboard(d);
      setHistoryItems(hist.items || []);
      showToast('History record deleted.');
    } catch (err) {
      showToast(err.message, 'error');
    }
  };

  const handleClearHistory = async () => {
    if (!window.confirm('Clear all of your saved processing history?')) return;
    try {
      await api.clearHistory();
      setActiveSessionId(null);
      const [d, hist] = await Promise.all([api.getDashboard(), api.listHistory(50)]);
      setDashboard(d);
      setHistoryItems(hist.items || []);
      showToast('Your processing history has been cleared.');
    } catch (err) {
      showToast(err.message, 'error');
    }
  };

  // Drag-and-drop anywhere on the hero canvas
  const handleHeroDragEnter = (e) => {
    if (workspaceOpen) return;
    if (!e.dataTransfer?.types?.includes('Files')) return;
    e.preventDefault();
    dragDepthRef.current += 1;
    setHeroDragging(true);
  };

  const handleHeroDragOver = (e) => {
    if (workspaceOpen) return;
    if (!e.dataTransfer?.types?.includes('Files')) return;
    e.preventDefault();
  };

  const handleHeroDragLeave = (e) => {
    if (workspaceOpen) return;
    if (!e.dataTransfer?.types?.includes('Files')) return;
    e.preventDefault();
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
    if (dragDepthRef.current === 0) setHeroDragging(false);
  };

  const handleHeroDrop = async (e) => {
    if (workspaceOpen) return;
    e.preventDefault();
    dragDepthRef.current = 0;
    setHeroDragging(false);
    const dropped = Array.from(e.dataTransfer?.files || []);
    if (!dropped.length) return;

    if (currentUser) {
      setWorkspaceOpen(true);
      setActiveView('upload');
      await handleUploadFiles(dropped);
    } else {
      setPendingFiles(dropped);
      setWorkspaceOpen(true);
    }
  };

  const handleAirborneParticles = useCallback((points) => {
    headlineRef.current?.checkSplashPoints(points);
  }, []);

  const openWorkspaceToUpload = () => {
    if (currentUser) setActiveView('upload');
    setWorkspaceOpen(true);
  };

  const activeNav = NAV_ITEMS.find((n) => n.id === activeView);

  return (
    <div
      className="relative min-h-[100dvh] w-full overflow-hidden tokenly-theme-transition"
      style={{ backgroundColor: 'var(--bg-hero)' }}
      onDragEnter={handleHeroDragEnter}
      onDragOver={handleHeroDragOver}
      onDragLeave={handleHeroDragLeave}
      onDrop={handleHeroDrop}
    >
      {/* Interactive 60fps Particle Bed & Floating Pill Badges */}
      <ParticleField
        onCanvasClick={toggleTheme}
        onAirborneParticles={handleAirborneParticles}
        paused={workspaceOpen}
      />

      {/* Minimal Fixed Transparent Header */}
      <header className="fixed inset-x-0 top-0 z-30 flex items-center justify-between px-6 py-5 sm:px-10 pointer-events-none">
        <button
          type="button"
          onClick={() => setWorkspaceOpen(false)}
          className="pointer-events-auto inline-flex items-center gap-2.5 text-white focus:outline-none group"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-full border border-white/30 bg-white/10 text-sm font-extrabold backdrop-blur-sm transition group-hover:scale-105">
            +
          </span>
          <span className="text-lg font-bold tracking-tight">Tokenly</span>
        </button>

        <div className="pointer-events-auto flex items-center gap-2.5">
          <button
            type="button"
            onClick={toggleTheme}
            aria-label={theme === 'cobalt' ? 'Switch to Matte Dark Mode' : 'Switch to Cobalt Mode'}
            title={theme === 'cobalt' ? 'Switch to Matte Dark Mode' : 'Switch to Cobalt Mode'}
            className="flex h-10 w-10 items-center justify-center rounded-full border border-white/25 bg-white/10 text-white backdrop-blur-sm transition hover:bg-white/20"
          >
            {theme === 'cobalt' ? <Moon className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
          </button>

          <button
            type="button"
            onClick={openWorkspaceToUpload}
            className="tokenly-cta rounded-full px-5 py-2.5 text-sm font-semibold shadow-sm focus:outline-none focus:ring-2 focus:ring-white/60"
          >
            {currentUser ? 'Upload Image' : 'Try Tokenly'}
          </button>
        </div>
      </header>

      {/* Hero Centerpiece (Upper-Middle Area, Uncluttered Canvas) */}
      <main className="pointer-events-none relative z-20 flex min-h-[100dvh] flex-col items-center justify-start px-6 pt-[22vh] sm:pt-[24vh]">
        <p className="mb-5 text-center text-[11px] sm:text-xs font-semibold uppercase tracking-[0.26em] text-white/75 select-none">
          Extract AI-ready context from any image
        </p>

        <div className="pointer-events-auto">
          <ReactiveHeadline ref={headlineRef} />
        </div>
      </main>

      {/* Full-Viewport Drag-and-Drop Overlay */}
      {heroDragging && !workspaceOpen && (
        <div className="fixed inset-0 z-40 flex flex-col items-center justify-center bg-black/45 backdrop-blur-sm pointer-events-none animate-fade-in">
          <div className="flex flex-col items-center rounded-3xl border-2 border-dashed border-white/70 px-12 py-10 text-center text-white">
            <UploadCloud className="h-12 w-12 mb-3" />
            <p className="text-xl font-bold tracking-tight">Drop images or PDFs to extract</p>
            <p className="mt-1 text-xs text-white/75">PNG, JPG, JPEG, PDF supported</p>
          </div>
        </div>
      )}

      {/* Workspace Overlay: Auth when signed out, full 7-view Studio when signed in */}
      {workspaceOpen && !currentUser && (
        <AuthView
          onLogin={handleLogin}
          onRegister={handleRegister}
          backendStatus={backendStatus}
          onRetryConnection={() => probeBackend({ retryOnce: false })}
          onClose={() => {
            setWorkspaceOpen(false);
            setPendingFiles([]);
          }}
          pendingFileCount={pendingFiles.length}
        />
      )}

      {workspaceOpen && currentUser && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 backdrop-blur-md p-2 sm:p-5 animate-fade-in"
          role="dialog"
          aria-modal="true"
          aria-label="Tokenly Workspace"
        >
          <div className="relative flex h-full w-full max-w-[1380px] overflow-hidden rounded-3xl bg-slate-50 text-slate-900 shadow-2xl animate-drawer-in">
            <Sidebar
              activeView={activeView}
              onSelect={setActiveView}
              mobileOpen={mobileOpen}
              setMobileOpen={setMobileOpen}
              health={health}
              user={currentUser}
              onLogout={handleLogout}
              onDeleteAccount={handleDeleteAccount}
              onCloseWorkspace={() => setWorkspaceOpen(false)}
            />

            <div className="flex flex-1 flex-col min-w-0 h-full">
              <div className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
                <div className="flex items-center gap-3 min-w-0">
                  <div className="lg:hidden">
                    <Sidebar
                      variant="mobile"
                      activeView={activeView}
                      onSelect={setActiveView}
                      mobileOpen={mobileOpen}
                      setMobileOpen={setMobileOpen}
                      health={health}
                      user={currentUser}
                      onLogout={handleLogout}
                      onDeleteAccount={handleDeleteAccount}
                      onCloseWorkspace={() => setWorkspaceOpen(false)}
                    />
                  </div>
                  <span className="truncate text-sm font-semibold text-slate-900">
                    {activeNav?.label}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  {tokenAnalysis && (
                    <span className="hidden sm:inline-flex badge bg-emerald-50 text-emerald-700 border border-emerald-200 font-mono">
                      Est. saved: {tokenAnalysis.savings_percent_estimated.toFixed(1)}%
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={refreshSystem}
                    className="btn-secondary py-1.5 px-3 text-xs"
                    title="Refresh workspace"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    <span className="hidden sm:inline">Refresh</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setWorkspaceOpen(false);
                      setMobileOpen(false);
                    }}
                    className="rounded-full border border-slate-200 bg-white p-2 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900"
                    aria-label="Close workspace"
                    title="Back to Tokenly Canvas (Esc)"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              </div>

              <div className="flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">
                <div className="mx-auto max-w-5xl">
                  {activeView === 'dashboard' && (
                    <DashboardView
                      dashboard={dashboard}
                      health={health}
                      user={currentUser}
                      onNavigate={setActiveView}
                      onLoadHistoryItem={loadHistoryRecordIntoWorkspace}
                    />
                  )}

                  {activeView === 'upload' && (
                    <UploadView
                      files={files}
                      selectedFileIds={selectedFileIds}
                      onToggleSelect={handleToggleSelectFile}
                      onUploadFiles={handleUploadFiles}
                      onDeleteFile={handleDeleteFile}
                      onRunOCR={handleRunOCR}
                      uploading={uploading}
                      ocrRunning={ocrRunning}
                      ocrProgress={ocrProgress}
                      ocrResults={ocrResults}
                      health={health}
                    />
                  )}

                  {activeView === 'extracted' && (
                    <ExtractedTextView
                      originalText={originalText}
                      editedText={editedText}
                      onChangeOriginal={setOriginalText}
                      onChangeEdited={setEditedText}
                      onOptimize={handleOptimize}
                      onOpenSettings={() => setActiveView('settings')}
                      optimizing={optimizing}
                      ocrWarnings={ocrWarnings}
                    />
                  )}

                  {activeView === 'settings' && (
                    <OptimizationSettingsView
                      providers={providers}
                      selectedProvider={selectedProvider || health?.default_provider || 'heuristic'}
                      onSelectProvider={(id) => {
                        userPickedProviderRef.current = true;
                        setSelectedProvider(id);
                      }}
                      options={options}
                      onChangeOptions={setOptions}
                      allowFallback={allowFallback}
                      onToggleFallback={setAllowFallback}
                      saveToHistory={saveToHistory}
                      onToggleSaveToHistory={setSaveToHistory}
                      onOptimize={handleOptimize}
                      optimizing={optimizing}
                      hasText={Boolean((editedText || originalText).trim())}
                    />
                  )}

                  {activeView === 'tokens' && (
                    <TokenAnalysisView
                      originalText={originalText}
                      optimizedText={optimizedText}
                      tokenAnalysis={tokenAnalysis}
                      optimizationMeta={optimizationMeta}
                      onNavigatePrompt={() => setActiveView('prompt')}
                    />
                  )}

                  {activeView === 'prompt' && (
                    <GeneratedPromptView
                      promptFields={promptFields}
                      onChangeFields={setPromptFields}
                      generatedPrompt={generatedPrompt}
                      onChangePrompt={setGeneratedPrompt}
                      promptMetrics={promptMetrics}
                      onGenerate={handleGeneratePrompt}
                      onSavePrompt={handleSavePrompt}
                      generating={generatingPrompt}
                      saving={savingPrompt}
                      hasSessionId={Boolean(activeSessionId)}
                      onCopy={handleCopyPrompt}
                    />
                  )}

                  {activeView === 'history' && (
                    <HistoryView
                      items={historyItems}
                      onLoadItem={loadHistoryRecordIntoWorkspace}
                      onDeleteItem={handleDeleteHistoryItem}
                      onClearAll={handleClearHistory}
                    />
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      <Toast toast={toast} onClose={() => setToast(null)} />
    </div>
  );
}
