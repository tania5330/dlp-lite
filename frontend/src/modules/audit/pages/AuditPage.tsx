import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Activity, CheckCircle2, Download, FileJson, RefreshCw, ScrollText, ShieldCheck, ShieldX, X } from 'lucide-react';
import { auditApi, AuditActivityRow, AuditEntry } from '@/api/audit.api';
import { DataTable } from '@/components/ui/DataTable';
import { Badge } from '@/components/ui/Badges';
import { PageHeader } from '@/components/ui/PageHeader';
import { Pagination } from '@/components/ui/Pagination';
import { Can } from '@/components/ui/Can';
import { useToast } from '@/contexts/ToastContext';
import { downloadFile } from '@/lib/export';
import { formatDateTime } from '@/lib/severity';
import { useT } from '@/lib/i18n';
import { cn } from '@/lib/cn';

type Tab = 'log' | 'activity';

export function AuditPage() {
  const t = useT();
  const toast = useToast();
  const [tab, setTab] = useState<Tab>('log');
  const [page, setPage] = useState(1);
  const [size] = useState(50);
  const [module, setModule] = useState('');
  const [action, setAction] = useState('');
  const [username, setUsername] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [onlyErrors, setOnlyErrors] = useState(false);

  const params = useMemo(
    () => ({
      page,
      size,
      ...(module ? { module } : {}),
      ...(action ? { action } : {}),
      ...(username ? { username } : {}),
      ...(dateFrom ? { date_from: dateFrom } : {}),
      ...(dateTo ? { date_to: dateTo } : {}),
      ...(onlyErrors ? { only_errors: true } : {}),
    }),
    [page, size, module, action, username, dateFrom, dateTo, onlyErrors],
  );

  const { data, isLoading } = useQuery({
    queryKey: ['audit', params],
    queryFn: () => auditApi.list(params),
    enabled: tab === 'log',
  });

  const activityParams = useMemo(
    () => ({
      ...(dateFrom ? { date_from: dateFrom } : {}),
      ...(dateTo ? { date_to: dateTo } : {}),
    }),
    [dateFrom, dateTo],
  );

  const activity = useQuery({
    queryKey: ['audit', 'activity', activityParams],
    queryFn: () => auditApi.activity(activityParams),
    enabled: tab === 'activity',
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
    if (dateFrom) qs.set('date_from', dateFrom);
    if (dateTo) qs.set('date_to', dateTo);
    if (onlyErrors) qs.set('only_errors', 'true');
    return `/audit/export?${qs.toString()}`;
  };

  const onExport = async (fmt: 'csv' | 'json') => {
    try {
      await downloadFile(buildQuery(fmt), `auditoria.${fmt}`);
      toast.success(t('audit.export.success'), fmt.toUpperCase());
    } catch {
      toast.error(t('audit.export.error'));
    }
  };

  const hasFilters = Boolean(module || action || username || dateFrom || dateTo || onlyErrors);
  const clearFilters = () => {
    setModule('');
    setAction('');
    setUsername('');
    setDateFrom('');
    setDateTo('');
    setOnlyErrors(false);
    setPage(1);
  };

  const chain = verify.data;

  const tabs: { id: Tab; label: string; icon: typeof ScrollText }[] = [
    { id: 'log', label: t('audit.tab.log'), icon: ScrollText },
    { id: 'activity', label: t('audit.tab.activity'), icon: Activity },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={t('audit.title')}
        subtitle={t('audit.subtitle')}
        actions={
          <div className="flex items-center gap-2">
            <button type="button" className="btn-secondary" onClick={() => verify.refetch()}>
              <RefreshCw className={`h-4 w-4 ${verify.isFetching ? 'animate-spin' : ''}`} />
              {t('audit.verify')}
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
              {chain.ok ? t('audit.chainOk') : t('audit.chainFail', { id: chain.failed_id ?? '?' })}
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {t('audit.verified', { n: chain.entries })}
            </p>
          </div>
        </div>
      )}

      <div className="flex items-center gap-1 border-b border-slate-200 dark:border-slate-800">
        {tabs.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setTab(item.id)}
            className={cn(
              '-mb-px flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors',
              tab === item.id
                ? 'border-brand-600 text-brand-700 dark:text-brand-300'
                : 'border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200',
            )}
          >
            <item.icon className="h-4 w-4" />
            {item.label}
          </button>
        ))}
      </div>

      <div className="card p-4">
        <div className="flex flex-wrap items-end gap-3">
          {tab === 'log' && (
            <>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {t('audit.filter.module')}
                </label>
                <input
                  className="input w-40"
                  placeholder={t('audit.modulePlaceholder')}
                  value={module}
                  onChange={(e) => {
                    setModule(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {t('audit.filter.action')}
                </label>
                <input
                  className="input w-40"
                  placeholder={t('audit.actionPlaceholder')}
                  value={action}
                  onChange={(e) => {
                    setAction(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
              <div className="min-w-[180px] flex-1">
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {t('audit.filter.user')}
                </label>
                <input
                  className="input"
                  placeholder={t('audit.userPlaceholder')}
                  value={username}
                  onChange={(e) => {
                    setUsername(e.target.value);
                    setPage(1);
                  }}
                />
              </div>
            </>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              {t('audit.filter.dateFrom')}
            </label>
            <input type="date" className="input w-40" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              {t('audit.filter.dateTo')}
            </label>
            <input type="date" className="input w-40" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>

          {tab === 'log' && (
            <label className="flex cursor-pointer items-center gap-2 pb-2 text-sm text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                className="h-4 w-4 rounded border-slate-300 accent-red-600"
                checked={onlyErrors}
                onChange={(e) => {
                  setOnlyErrors(e.target.checked);
                  setPage(1);
                }}
              />
              {t('audit.filter.onlyErrors')}
            </label>
          )}

          {hasFilters && (
            <button type="button" className="btn-ghost" onClick={clearFilters}>
              <X className="h-4 w-4" />
              {t('common.clear')}
            </button>
          )}

          {tab === 'log' && (
            <div className="ml-auto flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <ShieldCheck className="h-4 w-4" />
              {t('audit.entries', { n: data?.total ?? 0 })}
            </div>
          )}
        </div>
      </div>

      {tab === 'log' ? (
        <>
          <DataTable<AuditEntry>
            data={data?.items ?? []}
            loading={isLoading}
            rowKey={(r) => r.id}
            emptyMessage={t('audit.empty')}
            columns={[
              {
                key: 'created_at',
                header: t('audit.col.date'),
                sortable: true,
                accessor: (r) => r.created_at ?? '',
                render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.created_at)}</span>,
              },
              { key: 'username', header: t('audit.col.user'), accessor: (r) => r.username ?? '—' },
              {
                key: 'module',
                header: t('audit.col.module'),
                accessor: (r) => r.module ?? '—',
                render: (r) => (
                  <Badge className="bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {r.module ?? 'system'}
                  </Badge>
                ),
              },
              { key: 'action', header: t('audit.col.action'), accessor: (r) => r.action },
              {
                key: 'endpoint',
                header: t('audit.col.methodPath'),
                className: 'max-w-[260px]',
                render: (r) => (
                  <span
                    className="block truncate font-mono text-xs text-slate-500 dark:text-slate-400"
                    title={`${r.method ?? ''} ${r.path ?? ''}`}
                  >
                    <b className="text-slate-600 dark:text-slate-300">{r.method ?? '—'}</b> {r.path ?? ''}
                  </span>
                ),
              },
              {
                key: 'status_code',
                header: t('audit.col.code'),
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
                header: t('audit.col.ip'),
                accessor: (r) => r.ip ?? '—',
                render: (r) => <span className="font-mono text-xs">{r.ip ?? '—'}</span>,
              },
              {
                key: 'duration_ms',
                header: t('audit.col.duration'),
                sortable: true,
                accessor: (r) => r.duration_ms ?? 0,
                render: (r) => (r.duration_ms != null ? `${r.duration_ms} ms` : '—'),
              },
            ]}
          />

          <Pagination page={page} size={size} total={data?.total ?? 0} onChange={setPage} />
        </>
      ) : (
        <DataTable<AuditActivityRow>
          data={activity.data?.items ?? []}
          loading={activity.isLoading}
          rowKey={(r) => r.username}
          emptyMessage={t('audit.activity.empty')}
          columns={[
            { key: 'username', header: t('audit.activity.col.user'), accessor: (r) => r.username },
            {
              key: 'actions',
              header: t('audit.activity.col.actions'),
              sortable: true,
              accessor: (r) => r.actions,
              render: (r) => <span className="font-semibold">{r.actions}</span>,
            },
            { key: 'logins', header: t('audit.activity.col.logins'), sortable: true, accessor: (r) => r.logins },
            {
              key: 'errors',
              header: t('audit.activity.col.errors'),
              sortable: true,
              accessor: (r) => r.errors,
              render: (r) => (
                <span className={r.errors > 0 ? 'font-semibold text-red-600 dark:text-red-400' : ''}>{r.errors}</span>
              ),
            },
            {
              key: 'last_access',
              header: t('audit.activity.col.lastAccess'),
              sortable: true,
              accessor: (r) => r.last_access ?? '',
              render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.last_access)}</span>,
            },
          ]}
        />
      )}
    </div>
  );
}
