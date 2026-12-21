export const API = '/api';

export async function api(path, opts = {}) {
  const token = window.localStorage.getItem('maatram_access_token');
  const isFormData = opts.body instanceof FormData;
  const controller = new AbortController();
  const timeoutMs = opts.timeoutMs ?? 15000;
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  let response;
  try {
    response = await fetch(API + path, {
      ...opts,
      signal: opts.signal || controller.signal,
      headers: {
        ...(!isFormData ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(opts.headers || {}),
      },
    });
  } catch (err) {
    if (err?.name === 'AbortError') {
      throw Error('Server took too long to respond. Please ensure the FastAPI backend is running on port 8000.');
    }
    throw Error('Unable to reach server. Please ensure the FastAPI backend is running on port 8000.');
  } finally {
    window.clearTimeout(timer);
  }
  const data = await response.json().catch(() => ({ detail: 'Unexpected server response' }));
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail.map(issue => `${issue.loc?.slice(-1)[0] || 'Request'}: ${issue.msg}`).join('; ')
      : typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || 'Request failed');
    throw Error(detail);
  }
  if (data.access_token) window.localStorage.setItem('maatram_access_token', data.access_token);
  return data;
}
