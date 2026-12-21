const SAFE_DATA_MIME_RE = /^data:(image\/(png|jpeg|jpg|webp)|application\/(pdf|msword|vnd\.openxmlformats-officedocument\.wordprocessingml\.document));base64,[A-Za-z0-9+/=\s]+$/i;

export function safeExternalUrl(value) {
  if (!value || typeof value !== 'string') return null;
  const trimmed = value.trim();
  if (!trimmed) return null;
  if (trimmed.startsWith('/')) return trimmed.startsWith('//') ? null : trimmed;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === 'https:') return parsed.href;
    if (parsed.protocol === 'http:' && (parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1')) {
      return parsed.href;
    }
    return null;
  } catch {
    return null;
  }
}

export function safeAttachmentHref(value) {
  if (!value || typeof value !== 'string') return null;
  const trimmed = value.trim();
  if (!trimmed) return null;
  if (SAFE_DATA_MIME_RE.test(trimmed)) return trimmed;
  return safeExternalUrl(trimmed);
}

export function safeBase64DownloadHref(base64Data) {
  if (!base64Data || typeof base64Data !== 'string') return null;
  const clean = base64Data.replace(/\s+/g, '');
  if (!/^[A-Za-z0-9+/=]+$/.test(clean)) return null;
  return `data:application/octet-stream;base64,${clean}`;
}

export function safeMapUrl(lat, lng) {
  const latNum = Number(lat);
  const lngNum = Number(lng);
  if (!Number.isFinite(latNum) || !Number.isFinite(lngNum)) return null;
  if (latNum < -90 || latNum > 90 || lngNum < -180 || lngNum > 180) return null;
  return `https://www.google.com/maps?q=${encodeURIComponent(`${latNum},${lngNum}`)}`;
}
