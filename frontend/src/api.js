export const API = '/api';

export async function api(path, opts = {}) {
  const token = window.localStorage.getItem('maatram_access_token');
  const isFormData = opts.body instanceof FormData;
  const response = await fetch(API + path, {
    ...opts,
    headers: {
      ...(!isFormData ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(opts.headers || {}),
    },
  });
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
