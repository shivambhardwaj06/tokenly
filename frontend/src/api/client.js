/**
 * REST API client for the Tokenly FastAPI backend.
 * Uses `credentials: 'include'` so HttpOnly auth cookies are sent automatically.
 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

let unauthorizedHandler = null;
export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

export function getApiTargetLabel() {
  if (BASE_URL) return BASE_URL;
  return import.meta.env.DEV ? 'local development proxy' : 'configured API server';
}

async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const isFormData = options.body instanceof FormData;
  const timeoutMs = options.timeoutMs ?? 45000;

  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(options.headers || {}),
  };

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);

  let res;
  try {
    res = await fetch(url, {
      ...options,
      credentials: 'include',
      headers,
      signal: options.signal || controller.signal,
    });
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw new Error(
        'The server is taking longer than expected to respond. Please try again in a few seconds.'
      );
    }
    throw new Error(
      'Unable to reach the Tokenly server right now. Please check your connection or retry in a moment.'
    );
  } finally {
    clearTimeout(timeoutId);
  }

  let data = null;
  const contentType = (res.headers.get('content-type') || '').toLowerCase();
  if (contentType.includes('application/json')) {
    try {
      data = await res.json();
    } catch {
      data = null;
    }
  } else {
    const text = await res.text();
    // Catch SPA fallback HTML if VITE_API_BASE_URL was misconfigured in production
    if (contentType.includes('text/html') && path.startsWith('/api/')) {
      throw new Error(
        'API endpoint returned HTML instead of JSON. Please verify VITE_API_BASE_URL is configured correctly.'
      );
    }
    data = text ? { message: text } : null;
  }

  if (res.status === 401 && !options.skipAuthRedirect && unauthorizedHandler) {
    unauthorizedHandler();
  }

  if (!res.ok) {
    const msg =
      (data && (data.message || data.detail)) || `Request failed with status ${res.status}`;
    const err = new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  // Public health & non-error session probe
  getHealth: (timeoutMs = 35000) =>
    request('/api/health', { skipAuthRedirect: true, timeoutMs }),
  getSession: (timeoutMs = 35000) =>
    request('/api/auth/session', { skipAuthRedirect: true, timeoutMs }),
  getMe: () => request('/api/auth/me', { skipAuthRedirect: true }),

  // Auth & account
  register: (payload) =>
    request('/api/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
      skipAuthRedirect: true,
    }),
  login: (payload) =>
    request('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
      skipAuthRedirect: true,
    }),
  logout: () => request('/api/auth/logout', { method: 'POST', skipAuthRedirect: true }),
  deleteAccount: () => request('/api/auth/me', { method: 'DELETE' }),
  getAdminOverview: () => request('/api/admin/overview'),

  // Protected workspace APIs
  getProviders: () => request('/api/providers'),
  getDashboard: () => request('/api/dashboard'),

  uploadFiles: (fileList) => {
    const formData = new FormData();
    for (const f of fileList) {
      formData.append('files', f);
    }
    return request('/api/files/upload', { method: 'POST', body: formData, timeoutMs: 90000 });
  },
  listFiles: () => request('/api/files'),
  deleteFile: (fileId) => request(`/api/files/${fileId}`, { method: 'DELETE' }),
  runOCR: (fileIds, options = {}) =>
    request('/api/files/ocr', {
      method: 'POST',
      timeoutMs: 120000,
      body: JSON.stringify({
        file_ids: fileIds,
        prefer_pdf_text_layer: options.preferPdfTextLayer ?? true,
        preserve_layout: options.preserveLayout ?? true,
      }),
    }),

  optimizeText: (payload) =>
    request('/api/optimize', {
      method: 'POST',
      timeoutMs: 90000,
      body: JSON.stringify(payload),
    }),

  analyzeTokens: (originalText, optimizedText, encoding) =>
    request('/api/tokens/analyze', {
      method: 'POST',
      body: JSON.stringify({
        original_text: originalText,
        optimized_text: optimizedText,
        encoding: encoding || undefined,
      }),
    }),

  generatePrompt: (payload) =>
    request('/api/prompt/generate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listHistory: (limit = 50) => request(`/api/history?limit=${limit}`),
  getHistoryItem: (id) => request(`/api/history/${id}`),
  updateHistoryItem: (id, payload) =>
    request(`/api/history/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteHistoryItem: (id) => request(`/api/history/${id}`, { method: 'DELETE' }),
  clearHistory: () => request('/api/history', { method: 'DELETE' }),
};

export function formatBytes(bytes) {
  if (!bytes) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${(bytes / Math.pow(k, i)).toFixed(i === 0 ? 0 : 1)} ${sizes[i]}`;
}

export function formatDate(iso) {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}
