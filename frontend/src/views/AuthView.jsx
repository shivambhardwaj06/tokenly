import React, { useState } from 'react';
import { Loader2, Lock, ShieldCheck, X } from 'lucide-react';
import StatusBanner from '../components/StatusBanner.jsx';

export default function AuthView({
  onLogin,
  onRegister,
  backendOnline,
  onClose,
  pendingFileCount = 0,
}) {
  const [mode, setMode] = useState('login');
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      if (mode === 'login') {
        await onLogin({ email, password });
      } else {
        await onRegister({ full_name: fullName, email, password });
      }
    } catch (err) {
      setError(err.message || 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 backdrop-blur-md p-4 animate-fade-in">
      <div className="relative w-full max-w-md rounded-3xl bg-white p-7 text-slate-900 shadow-2xl animate-drawer-in">
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="absolute right-4 top-4 rounded-full p-2 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
            aria-label="Close sign in"
          >
            <X className="h-4 w-4" />
          </button>
        )}

        <div className="text-center space-y-1.5 mb-6">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-[#0044D4] text-white font-extrabold text-lg">
            +
          </div>
          <h2 className="text-xl font-bold tracking-tight text-slate-900">
            {mode === 'login' ? 'Sign in to Tokenly' : 'Create your Tokenly account'}
          </h2>
          <p className="text-xs text-slate-500">
            {pendingFileCount > 0
              ? `${pendingFileCount} file(s) ready — sign in to extract context privately.`
              : 'Private, per-user image-to-token workspace.'}
          </p>
        </div>

        <div className="grid grid-cols-2 rounded-full bg-slate-100 p-1 text-xs font-semibold mb-5">
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError('');
            }}
            className={`rounded-full py-2 transition ${
              mode === 'login' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('register');
              setError('');
            }}
            className={`rounded-full py-2 transition ${
              mode === 'register' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500'
            }`}
          >
            Create Account
          </button>
        </div>

        {!backendOnline && (
          <StatusBanner tone="error" title="Backend offline" className="mb-4">
            Cannot reach FastAPI at <code className="font-mono">http://127.0.0.1:8000</code>.
          </StatusBanner>
        )}

        {error && (
          <StatusBanner tone="error" className="mb-4">
            {error}
          </StatusBanner>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Rivera"
                className="input-field"
                autoComplete="name"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Email Address</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="input-field"
              autoComplete="email"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
            <input
              type="password"
              required
              minLength={mode === 'register' ? 8 : 1}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder={mode === 'register' ? 'Minimum 8 characters' : 'Enter password'}
              className="input-field"
              autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full inline-flex items-center justify-center gap-2 rounded-full bg-black py-2.5 px-5 text-sm font-semibold text-white transition hover:bg-neutral-800 disabled:opacity-50"
          >
            {submitting ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Lock className="h-4 w-4" />
            )}
            {mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>

        <div className="mt-5 pt-4 border-t border-slate-100 flex items-start gap-2 text-[11px] text-slate-500 leading-relaxed">
          <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600 mt-0.5" />
          <span>
            Files, extracted text, token analysis, and history stay strictly isolated to your
            account (Argon2id + HttpOnly session cookies).
          </span>
        </div>
      </div>
    </div>
  );
}
