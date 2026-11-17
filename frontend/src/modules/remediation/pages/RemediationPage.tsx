import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FolderLock, History, RotateCcw } from 'lucide-react';
import { remediationApi, RemediationAction } from '@/api/remediation.api';
import { findingsApi, Finding } from '@/api/findings.api';
import { DataTable } from '@/components/ui/DataTable';
import { SeverityBadge, StatusBadge } from '@/components/ui/Badges';
import { PageHeader } from '@/components/ui/PageHeader';
import { StatCard } from '@/components/ui/StatCard';
import { Can } from '@/components/ui/Can';
import { useToast } from '@/contexts/ToastContext';
import { cn } from '@/lib/cn';
import { formatDateTime } from '@/lib/severity';

const ACTION_LABEL: Record<string, string> = {
  quarantine: 'Cuarentena',
  restore: 'Restauración',
  tag: 'Etiquetado',
  alert: 'Alerta',
};

type Tab = 'quarantine' | 'history';

export function RemediationPage() {
  const [tab, setTab] = useState<Tab>('quarantine');
  const qc = useQueryClient();
  const toast = useToast();

  const quarantineFindings = useQuery({
    queryKey: ['findings', 'quarantined'],
    queryFn: () => findingsApi.list({ status: 'quarantined', size: 100 }),
  });

  const actions = useQuery({
    queryKey: ['remediation', 'actions'],
    queryFn: () => remediationApi.list({ size: 100 }),
  });

  const restore = useMutation({
    mutationFn: (id: number) => remediationApi.restoreFinding(id),
    onSuccess: () => {
      toast.success('Archivo restaurado desde cuarentena');
      qc.invalidateQueries({ queryKey: ['findings'] });
      qc.invalidateQueries({ queryKey: ['remediation'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
    },
    onError: (e: any) => toast.error('No se pudo restaurar', e?.response?.data?.detail?.message ?? ''),
  });

  const quarantined = quarantineFindings.data?.items ?? [];
  const history = actions.data?.items ?? [];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Remediación y cuarentena"
        subtitle="Archivos aislados de forma reversible, etiquetado de hallazgos y trazabilidad de acciones."
      />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="En cuarentena" value={quarantined.length} tone="purple" icon={<FolderLock className="h-5 w-5" />} />
        <StatCard label="Acciones registradas" value={actions.data?.total ?? 0} tone="brand" icon={<History className="h-5 w-5" />} />
        <StatCard
          label="Restauraciones"
          value={history.filter((a) => a.action_type === 'restore').length}
          tone="emerald"
          icon={<RotateCcw className="h-5 w-5" />}
        />
      </div>

      <div className="flex gap-2">
        {(
          [
            { id: 'quarantine', label: 'Archivos en cuarentena', icon: FolderLock },
            { id: 'history', label: 'Historial de acciones', icon: History },
          ] as const
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={cn(
              'btn',
              tab === t.id
                ? 'bg-brand-600 text-white hover:bg-brand-700'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800',
            )}
          >
            <t.icon className="h-4 w-4" />
            {t.label}
          </button>
        ))}
      </div>

      {tab === 'quarantine' ? (
        <DataTable<Finding>
          data={quarantined}
          loading={quarantineFindings.isLoading}
          rowKey={(r) => r.id}
          emptyMessage="No hay hallazgos en cuarentena actualmente."
          columns={[
            {
              key: 'severity',
              header: 'Severidad',
              accessor: (r) => r.severity,
              render: (r) => <SeverityBadge severity={r.severity} />,
            },
            { key: 'data_type', header: 'Tipo', accessor: (r) => r.data_type },
            {
              key: 'file_path',
              header: 'Archivo aislado',
              accessor: (r) => r.file_path ?? '',
              className: 'max-w-[340px]',
              render: (r) => (
                <span className="block truncate font-mono text-xs text-slate-600 dark:text-slate-300" title={r.file_path ?? ''}>
                  {r.file_path ?? '—'}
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
              accessor: (r) => r.detected_at ?? '',
              render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.detected_at)}</span>,
            },
            {
              key: 'actions',
              header: '',
              render: (r) => (
                <Can permission="remediation:execute">
                  <button
                    type="button"
                    className="btn-secondary px-3 py-1.5 text-xs"
                    onClick={() => restore.mutate(r.id)}
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Restaurar
                  </button>
                </Can>
              ),
            },
          ]}
        />
      ) : (
        <DataTable<RemediationAction>
          data={history}
          loading={actions.isLoading}
          rowKey={(r) => r.id}
          emptyMessage="Aún no se han ejecutado acciones de remediación."
          columns={[
            {
              key: 'action_type',
              header: 'Acción',
              accessor: (r) => r.action_type,
              render: (r) => (
                <span className="font-medium text-slate-700 dark:text-slate-200">
                  {ACTION_LABEL[r.action_type] ?? r.action_type}
                </span>
              ),
            },
            {
              key: 'severity',
              header: 'Severidad',
              accessor: (r) => r.severity ?? '',
              render: (r) => (r.severity ? <SeverityBadge severity={r.severity} /> : '—'),
            },
            { key: 'data_type', header: 'Tipo', accessor: (r) => r.data_type ?? '—' },
            {
              key: 'file_path',
              header: 'Archivo',
              accessor: (r) => r.file_path ?? '',
              className: 'max-w-[300px]',
              render: (r) => (
                <span className="block truncate font-mono text-xs text-slate-500 dark:text-slate-400" title={r.file_path ?? ''}>
                  {r.file_path ?? '—'}
                </span>
              ),
            },
            { key: 'actor_username', header: 'Actor', accessor: (r) => r.actor_username ?? '—' },
            {
              key: 'created_at',
              header: 'Fecha',
              sortable: true,
              accessor: (r) => r.created_at ?? '',
              render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.created_at)}</span>,
            },
          ]}
        />
      )}
    </div>
  );
}
