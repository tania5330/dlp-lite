import { useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Filter, RotateCcw, ShieldOff, Tag, X } from 'lucide-react';
import { findingsApi, Finding } from '@/api/findings.api';
import { DataTable } from '@/components/ui/DataTable';
import { SeverityBadge, StatusBadge } from '@/components/ui/Badges';
import { PageHeader } from '@/components/ui/PageHeader';
import { Pagination } from '@/components/ui/Pagination';
import { ConfirmDialog } from '@/components/ui/ConfirmDialog';
import { Can } from '@/components/ui/Can';
import { useToast } from '@/contexts/ToastContext';
import { formatDateTime } from '@/lib/severity';

const SEVERITIES = ['critical', 'high', 'medium', 'low'];
const CATEGORIES = ['pii', 'credentials', 'financial'];
const STATUSES = ['open', 'quarantined', 'false_positive', 'dismissed'];

const CATEGORY_TEXT: Record<string, string> = {
  pii: 'Datos personales',
  credentials: 'Credenciales',
  financial: 'Financiero',
};

export function FindingsPage() {
  const qc = useQueryClient();
  const toast = useToast();

  const [page, setPage] = useState(1);
  const [size] = useState(25);
  const [q, setQ] = useState('');
  const [severity, setSeverity] = useState('');
  const [status, setStatus] = useState('');
  const [category, setCategory] = useState('');
  const [selected, setSelected] = useState<number[]>([]);
  const [dismissTarget, setDismissTarget] = useState<number[] | null>(null);
  const [reason, setReason] = useState('Marcado manualmente como falso positivo');

  const params = useMemo(
    () => ({
      page,
      size,
      ...(severity ? { severity } : {}),
      ...(status ? { status } : {}),
      ...(category ? { category } : {}),
      ...(q ? { q } : {}),
    }),
    [page, size, severity, status, category, q],
  );

  const { data, isLoading } = useQuery({
    queryKey: ['findings', params],
    queryFn: () => findingsApi.list(params),
  });

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['findings'] });
    qc.invalidateQueries({ queryKey: ['dashboard'] });
    qc.invalidateQueries({ queryKey: ['remediation'] });
  };

  const dismiss = useMutation({
    mutationFn: ({ ids, why }: { ids: number[]; why: string }) => findingsApi.bulkDismiss(ids, why),
    onSuccess: (res) => {
      toast.success('Falsos positivos registrados', `${res.updated ?? 0} hallazgo(s) actualizados`);
      setSelected([]);
      setDismissTarget(null);
      invalidate();
    },
    onError: () => toast.error('No se pudo marcar como falso positivo'),
  });

  const quarantine = useMutation({
    mutationFn: (id: number) => findingsApi.quarantine(id),
    onSuccess: () => {
      toast.success('Archivo movido a cuarentena');
      invalidate();
    },
    onError: (e: any) =>
      toast.error('No se pudo poner en cuarentena', e?.response?.data?.detail?.message ?? ''),
  });

  const restore = useMutation({
    mutationFn: (id: number) => findingsApi.restore(id),
    onSuccess: () => {
      toast.success('Archivo restaurado desde cuarentena');
      invalidate();
    },
    onError: (e: any) =>
      toast.error('No se pudo restaurar', e?.response?.data?.detail?.message ?? ''),
  });

  const rows = data?.items ?? [];
  const allSelected = rows.length > 0 && rows.every((r) => selected.includes(r.id));

  const toggleAll = () => {
    setSelected(allSelected ? [] : rows.map((r) => r.id));
  };

  const clearFilters = () => {
    setQ('');
    setSeverity('');
    setStatus('');
    setCategory('');
    setPage(1);
  };

  const hasFilters = Boolean(q || severity || status || category);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Hallazgos DLP"
        subtitle="Datos sensibles, credenciales y registros financieros detectados en los repositorios monitoreados."
        actions={
          <Can permission="finding:dismiss">
            <button
              type="button"
              className="btn-secondary"
              disabled={selected.length === 0}
              onClick={() => setDismissTarget(selected)}
            >
              <ShieldOff className="h-4 w-4" />
              Marcar falsos positivos ({selected.length})
            </button>
          </Can>
        }
      />

      <div className="card p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1">
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Buscar
            </label>
            <input
              className="input"
              placeholder="Ruta de archivo o tipo de dato…"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Severidad
            </label>
            <select
              className="input w-40"
              value={severity}
              onChange={(e) => {
                setSeverity(e.target.value);
                setPage(1);
              }}
            >
              <option value="">Todas</option>
              {SEVERITIES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Estado
            </label>
            <select
              className="input w-40"
              value={status}
              onChange={(e) => {
                setStatus(e.target.value);
                setPage(1);
              }}
            >
              <option value="">Todos</option>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Categoría
            </label>
            <select
              className="input w-44"
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setPage(1);
              }}
            >
              <option value="">Todas</option>
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {CATEGORY_TEXT[c]}
                </option>
              ))}
            </select>
          </div>

          {hasFilters && (
            <button type="button" className="btn-ghost" onClick={clearFilters}>
              <X className="h-4 w-4" />
              Limpiar
            </button>
          )}

          <div className="ml-auto flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <Filter className="h-4 w-4" />
            {data?.total ?? 0} resultados
          </div>
        </div>
      </div>

      <DataTable<Finding>
        data={rows}
        loading={isLoading}
        rowKey={(r) => r.id}
        emptyMessage="No se encontraron hallazgos con los filtros aplicados."
        columns={[
          {
            key: 'select',
            header: '',
            className: 'w-10',
            render: (r) => (
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-slate-300 accent-brand-600"
                checked={selected.includes(r.id)}
                onClick={(e) => e.stopPropagation()}
                onChange={(e) =>
                  setSelected((prev) => (e.target.checked ? [...prev, r.id] : prev.filter((i) => i !== r.id)))
                }
              />
            ),
          },
          {
            key: 'severity',
            header: 'Severidad',
            sortable: true,
            accessor: (r) => r.severity,
            render: (r) => <SeverityBadge severity={r.severity} />,
          },
          { key: 'data_type', header: 'Tipo', accessor: (r) => r.data_type },
          {
            key: 'category',
            header: 'Categoría',
            accessor: (r) => r.category,
            render: (r) => CATEGORY_TEXT[r.category] ?? r.category,
          },
          {
            key: 'file_path',
            header: 'Archivo',
            accessor: (r) => r.file_path ?? '',
            className: 'max-w-[240px]',
            render: (r) => (
              <span className="block truncate font-mono text-xs text-slate-500 dark:text-slate-400" title={r.file_path ?? ''}>
                {r.file_path ?? '—'}
              </span>
            ),
          },
          {
            key: 'confidence',
            header: 'Conf.',
            sortable: true,
            accessor: (r) => r.confidence,
            render: (r) => `${Math.round((r.confidence ?? 0) * 100)}%`,
          },
          {
            key: 'snippet',
            header: 'Extracto',
            className: 'max-w-[220px]',
            render: (r) => (
              <span className="block truncate font-mono text-xs text-slate-500 dark:text-slate-400" title={r.snippet ?? ''}>
                {r.snippet ?? '—'}
              </span>
            ),
          },
          {
            key: 'status',
            header: 'Estado',
            accessor: (r) => r.status,
            render: (r) => <StatusBadge status={r.status} />,
          },
          {
            key: 'detected_at',
            header: 'Detectado',
            sortable: true,
            accessor: (r) => r.detected_at ?? '',
            render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.detected_at)}</span>,
          },
          {
            key: 'actions',
            header: 'Acciones',
            render: (r) => (
              <div className="flex items-center gap-2 whitespace-nowrap">
                <Can permission="finding:dismiss">
                  <button
                    type="button"
                    title="Marcar como falso positivo"
                    className="rounded-md p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-red-600 dark:hover:bg-slate-800"
                    onClick={(e) => {
                      e.stopPropagation();
                      setReason('Marcado manualmente como falso positivo');
                      setDismissTarget([r.id]);
                    }}
                  >
                    <ShieldOff className="h-4 w-4" />
                  </button>
                </Can>
                <Can permission="remediation:execute">
                  {r.status === 'quarantined' ? (
                    <button
                      type="button"
                      title="Restaurar desde cuarentena"
                      className="rounded-md p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-emerald-600 dark:hover:bg-slate-800"
                      onClick={(e) => {
                        e.stopPropagation();
                        restore.mutate(r.id);
                      }}
                    >
                      <RotateCcw className="h-4 w-4" />
                    </button>
                  ) : (
                    <button
                      type="button"
                      title="Mover a cuarentena"
                      className="rounded-md p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-amber-600 dark:hover:bg-slate-800"
                      onClick={(e) => {
                        e.stopPropagation();
                        quarantine.mutate(r.id);
                      }}
                    >
                      <Tag className="h-4 w-4" />
                    </button>
                  )}
                </Can>
              </div>
            ),
          },
        ]}
      />

      <div className="flex items-center justify-between gap-4">
        <label className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
          <input
            type="checkbox"
            className="h-4 w-4 rounded border-slate-300 accent-brand-600"
            checked={allSelected}
            onChange={toggleAll}
          />
          Seleccionar página
        </label>
        <Pagination page={page} size={size} total={data?.total ?? 0} onChange={setPage} />
      </div>

      <ConfirmDialog
        open={dismissTarget !== null}
        title="Marcar como falso positivo"
        description="El hallazgo se registrará en el aprendizaje de falsos positivos para ajustar la detección."
        confirmLabel="Confirmar"
        onCancel={() => setDismissTarget(null)}
        onConfirm={() => {
          if (dismissTarget) dismiss.mutate({ ids: dismissTarget, why: reason });
        }}
      >
        <textarea
          className="input mt-4 min-h-[80px] resize-y"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder="Motivo del descarte…"
        />
      </ConfirmDialog>
    </div>
  );
}
