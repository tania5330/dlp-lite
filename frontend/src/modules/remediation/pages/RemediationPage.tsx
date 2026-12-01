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
import { useT } from '@/lib/i18n';

type Tab = 'quarantine' | 'history';

export function RemediationPage() {
  const t = useT();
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
      toast.success(t('remediation.toast.restoreSuccess'));
      qc.invalidateQueries({ queryKey: ['findings'] });
      qc.invalidateQueries({ queryKey: ['remediation'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
    },
    onError: (e: any) => toast.error(t('remediation.toast.restoreError'), e?.response?.data?.detail?.message ?? ''),
  });

  const quarantined = quarantineFindings.data?.items ?? [];
  const history = actions.data?.items ?? [];

  return (
    <div className="space-y-5">
      <PageHeader title={t('remediation.title')} subtitle={t('remediation.subtitle')} />

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label={t('remediation.stat.quarantined')}
          value={quarantined.length}
          tone="purple"
          icon={<FolderLock className="h-5 w-5" />}
        />
        <StatCard
          label={t('remediation.stat.actions')}
          value={actions.data?.total ?? 0}
          tone="brand"
          icon={<History className="h-5 w-5" />}
        />
        <StatCard
          label={t('remediation.stat.restores')}
          value={history.filter((a) => a.action_type === 'restore').length}
          tone="emerald"
          icon={<RotateCcw className="h-5 w-5" />}
        />
      </div>

      <div className="flex gap-2">
        {(
          [
            { id: 'quarantine', label: t('remediation.tab.quarantine'), icon: FolderLock },
            { id: 'history', label: t('remediation.tab.history'), icon: History },
          ] as const
        ).map((tabItem) => (
          <button
            key={tabItem.id}
            type="button"
            onClick={() => setTab(tabItem.id)}
            className={cn(
              'btn',
              tab === tabItem.id
                ? 'bg-brand-600 text-white hover:bg-brand-700'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800',
            )}
          >
            <tabItem.icon className="h-4 w-4" />
            {tabItem.label}
          </button>
        ))}
      </div>

      {tab === 'quarantine' ? (
        <DataTable<Finding>
          data={quarantined}
          loading={quarantineFindings.isLoading}
          rowKey={(r) => r.id}
          emptyMessage={t('remediation.emptyQuarantine')}
          columns={[
            {
              key: 'severity',
              header: t('remediation.col.severity'),
              accessor: (r) => r.severity,
              render: (r) => <SeverityBadge severity={r.severity} />,
            },
            { key: 'data_type', header: t('remediation.col.type'), accessor: (r) => r.data_type },
            {
              key: 'file_path',
              header: t('remediation.col.isolatedFile'),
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
              header: t('remediation.col.status'),
              accessor: (r) => r.status,
              render: (r) => <StatusBadge status={r.status} />,
            },
            {
              key: 'detected_at',
              header: t('remediation.col.detected'),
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
                    {t('remediation.restore')}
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
          emptyMessage={t('remediation.emptyHistory')}
          columns={[
            {
              key: 'action_type',
              header: t('remediation.col.action'),
              accessor: (r) => r.action_type,
              render: (r) => (
                <span className="font-medium text-slate-700 dark:text-slate-200">
                  {t(`remediation.action.${r.action_type}`)}
                </span>
              ),
            },
            {
              key: 'severity',
              header: t('remediation.col.severity'),
              accessor: (r) => r.severity ?? '',
              render: (r) => (r.severity ? <SeverityBadge severity={r.severity} /> : '—'),
            },
            { key: 'data_type', header: t('remediation.col.type'), accessor: (r) => r.data_type ?? '—' },
            {
              key: 'file_path',
              header: t('remediation.col.file'),
              accessor: (r) => r.file_path ?? '',
              className: 'max-w-[300px]',
              render: (r) => (
                <span className="block truncate font-mono text-xs text-slate-500 dark:text-slate-400" title={r.file_path ?? ''}>
                  {r.file_path ?? '—'}
                </span>
              ),
            },
            { key: 'actor_username', header: t('remediation.col.actor'), accessor: (r) => r.actor_username ?? '—' },
            {
              key: 'created_at',
              header: t('remediation.col.date'),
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
