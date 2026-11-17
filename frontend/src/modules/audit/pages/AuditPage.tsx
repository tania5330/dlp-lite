import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, Download, FileJson, RefreshCw, ShieldCheck, ShieldX, X } from 'lucide-react';
import { auditApi, AuditEntry } from '@/api/audit.api';
import { DataTable } from '@/components/ui/DataTable';
import { Badge } from '@/components/ui/Badges';
import { PageHeader } from '@/components/ui/PageHeader';
import { Pagination } from '@/components/ui/Pagination';
import { Can } from '@/components/ui/Can';
import { useToast } from '@/contexts/ToastContext';
import { downloadFile } from '@/lib/export';
import { formatDateTime } from '@/lib/severity';

export function AuditPage() {
  const toast = useToast();
  const [page, setPage] = useState(1);
  const [size] = useState(50);
  const [module, setModule] = useState('');
  const [action, setAction] = useState('');
  const [username, setUsername] = useState('');

  const params = useMemo(
    () => ({
      page,
      size,
      ...(module ? { module } : {}),
      ...(action ? { action } : {}),
      ...(username ? { username } : {}),
    }),
    [page, size, module, action, username],
  );

  const { data, isLoading } = useQuery({
    queryKey: ['audit', params],
    queryFn: () => auditApi.list(params),
  });

  const verify = useQuery({
    queryKey: ['audit', 'verify'],
    queryFn: auditApi.verify,
    enabled: false,
  });

  const buildQuery = (fmt: string) => {
    const qs = new URLSearchParams({ fmt });
    if (module) qs.set('module', module);
    if (action) qs.set('action', action);
    if (username) qs.set('username', username);
    return `/audit/export?${qs.toString()}`;
  };

  const onExport = async (fmt: 'csv' | 'json') => {
    try {
      await downloadFile(buildQuery(fmt), `auditoria.${fmt}`);
      toast.success('Exportación descargada', fmt.toUpperCase());
    } catch {
      toast.error('No se pudo exportar la bitácora');
    }
  };

  const hasFilters = Boolean(module || action || username);
  const clearFilters = () => {
    setModule('');
    setAction('');
    setUsername('');
    setPage(1);
  };

  const chain = verify.data;

  return (
    <div className="space-y-5">
      <PageHeader
        title="Auditoría criptográfica"
        subtitle="Bitácora append-only con cadena de hashes (tamper-evident) de accesos y acciones por módulo."
        actions={
          <div className="flex items-center gap-2">
            <button type="button" className="btn-secondary" onClick={() => verify.refetch()}>
              <RefreshCw className={`h-4 w-4 ${verify.isFetching ? 'animate-spin' : ''}`} />
              Verificar integridad
            </button>
            <Can permission="audit:export">
              <button type="button" className="btn-secondary" onClick={() => onExport('csv')}>
                <Download className="h-4 w-4" />
                CSV
              </button>
            </Can>
            <Can permission="audit:export">
              <button type="button" className="btn-secondary" onClick={() => onExport('json')}>
                <FileJson className="h-4 w-4" />
                JSON
              </button>
            </Can>
          </div>
        }
      />

      {chain && (
        <div
          className={`card flex items-center gap-3 p-4 ${
            chain.ok
              ? 'border-emerald-200 bg-emerald-50/60 dark:border-emerald-500/30 dark:bg-emerald-500/10'
              : 'border-red-200 bg-red-50/60 dark:border-red-500/30 dark:bg-red-500/10'
          }`}
        >
          {chain.ok ? (
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
          ) : (
            <ShieldX className="h-5 w-5 text-red-600" />
          )}
          <div>
            <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">
              {chain.ok ? 'Cadena de integridad válida' : `Cadena alterada en el registro #${chain.failed_id}`}
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400">{chain.entries} entradas verificadas</p>
          </div>
        </div>
      )}

      <div className="card p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Módulo
            </label>
            <input
              className="input w-44"
              placeholder="auth, findings…"
              value={module}
              onChange={(e) => {
                setModule(e.target.value);
                setPage(1);
              }}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Acción
            </label>
            <input
              className="input w-44"
              placeholder="login, quarantine…"
              value={action}
              onChange={(e) => {
                setAction(e.target.value);
                setPage(1);
              }}
            />
          </div>
          <div className="min-w-[200px] flex-1">
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Usuario
            </label>
            <input
              className="input"
              placeholder="nombre de usuario…"
              value={username}
              onChange={(e) => {
                setUsername(e.target.value);
                setPage(1);
              }}
            />
          </div>
          {hasFilters && (
            <button type="button" className="btn-ghost" onClick={clearFilters}>
              <X className="h-4 w-4" />
              Limpiar
            </button>
          )}
          <div className="ml-auto flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <ShieldCheck className="h-4 w-4" />
            {data?.total ?? 0} entradas
          </div>
        </div>
      </div>

      <DataTable<AuditEntry>
        data={data?.items ?? []}
        loading={isLoading}
        rowKey={(r) => r.id}
        emptyMessage="No hay registros de auditoría con los filtros aplicados."
        columns={[
          {
            key: 'created_at',
            header: 'Fecha y hora',
            sortable: true,
            accessor: (r) => r.created_at ?? '',
            render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.created_at)}</span>,
          },
          { key: 'username', header: 'Usuario', accessor: (r) => r.username ?? '—' },
          {
            key: 'module',
            header: 'Módulo',
            accessor: (r) => r.module ?? '—',
            render: (r) => <Badge className="bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">{r.module ?? 'system'}</Badge>,
          },
          { key: 'action', header: 'Acción', accessor: (r) => r.action },
          {
            key: 'endpoint',
            header: 'Método / Ruta',
            className: 'max-w-[260px]',
            render: (r) => (
              <span className="block truncate font-mono text-xs text-slate-500 dark:text-slate-400" title={`${r.method ?? ''} ${r.path ?? ''}`}>
                <b className="text-slate-600 dark:text-slate-300">{r.method ?? '—'}</b> {r.path ?? ''}
              </span>
            ),
          },
          {
            key: 'status_code',
            header: 'Código',
            accessor: (r) => r.status_code ?? 0,
            render: (r) => (
              <span
                className={
                  (r.status_code ?? 0) >= 400
                    ? 'font-semibold text-red-600 dark:text-red-400'
                    : 'text-slate-600 dark:text-slate-300'
                }
              >
                {r.status_code ?? '—'}
              </span>
            ),
          },
          {
            key: 'ip',
            header: 'IP',
            accessor: (r) => r.ip ?? '—',
            render: (r) => <span className="font-mono text-xs">{r.ip ?? '—'}</span>,
          },
          {
            key: 'duration_ms',
            header: 'Duración',
            sortable: true,
            accessor: (r) => r.duration_ms ?? 0,
            render: (r) => (r.duration_ms != null ? `${r.duration_ms} ms` : '—'),
          },
        ]}
      />

      <Pagination page={page} size={size} total={data?.total ?? 0} onChange={setPage} />
    </div>
  );
}
