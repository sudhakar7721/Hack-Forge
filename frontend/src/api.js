export const API = '/api';

export async function api(path, opts = {}) {
  const response = await fetch(API + path, {
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts,
  });
  const data = await response.json().catch(() => ({ detail: 'Unexpected server response' }));
  if (!response.ok) throw Error(data.detail || 'Request failed');
  return data;
}
