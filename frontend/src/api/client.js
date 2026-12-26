/**
 * REST API client for the ContextFlow FastAPI backend.
 * Uses `credentials: 'include'` so HttpOnly auth cookies are sent automatically.
 */

const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

let unauthorizedHandler = null;
export function setUnauthorizedHandler(fn) {
  unauthorizedHandler = fn;
}

async function request(path, options = {}) {
  const url = `${BASE_URL}${path}`;
  const isFormData = options.body instanceof FormData;

  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(options.headers || {}),
  };

  let res;
  try {
    res = await fetch(url, {
      ...options,
      credentials: 'include',
      headers,
    });
  } catch (err) {
    throw new Error(
      'Unable to reach the ContextFlow backend. Ensure FastAPI is running on http://127.0.0.1:8000.'
    );
  }

  let data = null;
  const contentType = res.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    data = await res.json();
  } else {
    const text = await res.text();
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
  // Public health
  getHealth: () => request('/api/health', { skipAuthRedirect: true }),

  // Auth & account
  getSession: () => request('/api/auth/session', { skipAuthRedirect: true }),
  getMe: () => request('/api/auth/me', { skipAuthRedirect: true }),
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
    return request('/api/files/upload', { method: 'POST', body: formData });
  },
  listFiles: () => request('/api/files'),
  deleteFile: (fileId) => request(`/api/files/${fileId}`, { method: 'DELETE' }),
  runOCR: (fileIds, options = {}) =>
    request('/api/files/ocr', {
      method: 'POST',
      body: JSON.stringify({
        file_ids: fileIds,
        prefer_pdf_text_layer: options.preferPdfTextLayer ?? true,
        preserve_layout: options.preserveLayout ?? true,
      }),
    }),

  optimizeText: (payload) =>
    request('/api/optimize', {
      method: 'POST',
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
