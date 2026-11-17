import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { FileText, HardDrive, Search, X } from 'lucide-react';
import { filesApi, FileItem } from '@/api/files.api';
import { repositoriesApi } from '@/api/repositories.api';
import { DataTable } from '@/components/ui/DataTable';
import { StatusBadge } from '@/components/ui/Badges';
import { PageHeader } from '@/components/ui/PageHeader';
import { Pagination } from '@/components/ui/Pagination';
import { formatBytes, formatDateTime } from '@/lib/severity';

const SCAN_STATUSES = ['pending', 'scanned', 'quarantined', 'error'];

export function FilesPage() {
  const [page, setPage] = useState(1);
  const [size] = useState(25);
  const [q, setQ] = useState('');
  const [scanStatus, setScanStatus] = useState('');
  const [repositoryId, setRepositoryId] = useState('');

  const params = useMemo(
    () => ({
      page,
      size,
      ...(q ? { q } : {}),
      ...(scanStatus ? { scan_status: scanStatus } : {}),
      ...(repositoryId ? { repository_id: Number(repositoryId) } : {}),
    }),
    [page, size, q, scanStatus, repositoryId],
  );

  const { data, isLoading } = useQuery({
    queryKey: ['files', params],
    queryFn: () => filesApi.list(params),
  });

  const { data: repositories } = useQuery({
    queryKey: ['repositories'],
    queryFn: repositoriesApi.list,
  });

  const hasFilters = Boolean(q || scanStatus || repositoryId);
  const clearFilters = () => {
    setQ('');
    setScanStatus('');
    setRepositoryId('');
    setPage(1);
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Archivos monitoreados"
        subtitle="Inventario de archivos descubiertos por el motor de escaneo incremental en cada repositorio."
      />

      <div className="card p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[220px] flex-1">
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Buscar
            </label>
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                className="input pl-9"
                placeholder="Ruta o hash del archivo…"
                value={q}
                onChange={(e) => {
                  setQ(e.target.value);
                  setPage(1);
                }}
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Estado
            </label>
            <select
              className="input w-44"
              value={scanStatus}
              onChange={(e) => {
                setScanStatus(e.target.value);
                setPage(1);
              }}
            >
              <option value="">Todos</option>
              {SCAN_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Repositorio
            </label>
            <select
              className="input w-52"
              value={repositoryId}
              onChange={(e) => {
                setRepositoryId(e.target.value);
                setPage(1);
              }}
            >
              <option value="">Todos</option>
              {(repositories ?? []).map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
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
            <HardDrive className="h-4 w-4" />
            {data?.total ?? 0} archivos
          </div>
        </div>
      </div>

      <DataTable<FileItem>
        data={data?.items ?? []}
        loading={isLoading}
        rowKey={(r) => r.id}
        emptyMessage="No hay archivos registrados con los filtros aplicados."
        columns={[
          {
            key: 'path',
            header: 'Archivo',
            accessor: (r) => r.path,
            className: 'max-w-[340px]',
            render: (r) => (
              <div className="flex items-center gap-2">
                <FileText className="h-4 w-4 shrink-0 text-slate-400" />
                <span className="truncate font-mono text-xs text-slate-600 dark:text-slate-300" title={r.path}>
                  {r.path}
                </span>
              </div>
            ),
          },
          { key: 'repository_name', header: 'Repositorio', accessor: (r) => r.repository_name ?? '—' },
          {
            key: 'size',
            header: 'Tamaño',
            sortable: true,
            accessor: (r) => r.size,
            render: (r) => formatBytes(r.size),
          },
          {
            key: 'findings',
            header: 'Hallazgos',
            sortable: true,
            accessor: (r) => r.findings,
            render: (r) => (
              <span
                className={
                  r.findings > 0
                    ? 'font-semibold text-red-600 dark:text-red-400'
                    : 'text-slate-400'
                }
              >
                {r.findings}
              </span>
            ),
          },
          {
            key: 'scan_status',
            header: 'Estado',
            accessor: (r) => r.scan_status,
            render: (r) => <StatusBadge status={r.scan_status} />,
          },
          {
            key: 'last_modified',
            header: 'Modificado',
            sortable: true,
            accessor: (r) => r.last_modified ?? '',
            render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.last_modified)}</span>,
          },
        ]}
      />

      <Pagination page={page} size={size} total={data?.total ?? 0} onChange={setPage} />
    </div>
  );
}
