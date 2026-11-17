import { client } from '@/api/client';

/** Guarda un Blob en disco disparando la descarga del navegador. */
export function saveBlob(blob: Blob, filename: string): void {
  const objectUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = objectUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objectUrl);
}

/**
 * Descarga autenticada desde la API (incluye el token JWT del interceptor).
 * `path` es relativo a `/api/v1`, p. ej. `/reports/<id>/download`.
 */
export async function downloadFile(path: string, fallbackName: string): Promise<void> {
  const res = await client.get(path, { responseType: 'blob' });
  const disposition = String(res.headers['content-disposition'] ?? '');
  const match = /filename\*?=(?:UTF-8''|")?([^";]+)/i.exec(disposition);
  const filename = match ? decodeURIComponent(match[1].replace(/"/g, '')) : fallbackName;
  saveBlob(res.data as Blob, filename);
}

/** Exporta un recurso devolviendo el texto plano (CSV/JSON). */
export async function fetchTextExport(path: string, params: Record<string, unknown> = {}): Promise<string> {
  const res = await client.get(path, { params, responseType: 'text' });
  return typeof res.data === 'string' ? res.data : String(res.data);
}
