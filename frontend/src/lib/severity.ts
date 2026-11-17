export type Severity = 'critical' | 'high' | 'medium' | 'low';

export const SEVERITY_ORDER: Record<string, number> = { critical: 4, high: 3, medium: 2, low: 1 };

export const SEVERITY_LABEL: Record<string, string> = {
  critical: 'Crítica',
  high: 'Alta',
  medium: 'Media',
  low: 'Baja',
};

export const SEVERITY_CLASS: Record<string, string> = {
  critical: 'bg-red-100 text-red-700 dark:bg-red-500/15 dark:text-red-300',
  high: 'bg-orange-100 text-orange-700 dark:bg-orange-500/15 dark:text-orange-300',
  medium: 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300',
  low: 'bg-sky-100 text-sky-700 dark:bg-sky-500/15 dark:text-sky-300',
};

export const SEVERITY_HEX: Record<string, string> = {
  critical: '#dc2626',
  high: '#ea580c',
  medium: '#d97706',
  low: '#0284c7',
};

export const STATUS_LABEL: Record<string, string> = {
  open: 'Abierto',
  quarantined: 'En cuarentena',
  reviewing: 'En revisión',
  false_positive: 'Falso positivo',
  dismissed: 'Descartado',
  scanned: 'Escaneado',
  pending: 'Pendiente',
};

export const STATUS_CLASS: Record<string, string> = {
  open: 'bg-blue-100 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300',
  quarantined: 'bg-purple-100 text-purple-700 dark:bg-purple-500/15 dark:text-purple-300',
  reviewing: 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300',
  false_positive: 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300',
  dismissed: 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300',
  scanned: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300',
  pending: 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300',
};

export const CATEGORY_LABEL: Record<string, string> = {
  pii: 'Datos personales',
  credentials: 'Credenciales',
  financial: 'Financiero',
};

export const CATEGORY_HEX: Record<string, string> = {
  pii: '#2563eb',
  credentials: '#dc2626',
  financial: '#7c3aed',
};

export function formatBytes(bytes: number | null | undefined): string {
  if (!bytes) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB'];
  let value = bytes;
  let i = 0;
  while (value >= 1024 && i < units.length - 1) {
    value /= 1024;
    i += 1;
  }
  return `${value.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString('es-ES', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit',
  });
}
