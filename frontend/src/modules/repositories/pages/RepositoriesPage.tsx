import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Cloud, HardDrive, Loader2, Network, Play, Plus, RefreshCw, Server } from 'lucide-react';
import { repositoriesApi, Repository, ScanRun } from '@/api/repositories.api';
import { PageHeader } from '@/components/ui/PageHeader';
import { Badge } from '@/components/ui/Badges';
import { DataTable } from '@/components/ui/DataTable';
import { Can } from '@/components/ui/Can';
import { useToast } from '@/contexts/ToastContext';
import { formatDateTime } from '@/lib/severity';
import { useT } from '@/lib/i18n';

const TYPE_ICON: Record<string, typeof Server> = {
  smb: Network,
  gdrive: Cloud,
  local: HardDrive,
};

interface FormState {
  name: string;
  type: string;
  base_path: string;
  cron_expression: string;
  semantic_threshold: number;
  auto_quarantine: boolean;
}

const EMPTY_FORM: FormState = {
  name: '',
  type: 'local',
  base_path: '',
  cron_expression: '0 */6 * * *',
  semantic_threshold: 0.75,
  auto_quarantine: false,
};

export function RepositoriesPage() {
  const t = useT();
  const qc = useQueryClient();
  const toast = useToast();
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [runsFor, setRunsFor] = useState<Repository | null>(null);

  const repos = useQuery({ queryKey: ['repositories'], queryFn: repositoriesApi.list });

  const runs = useQuery({
    queryKey: ['repositories', runsFor?.id, 'runs'],
    queryFn: () => repositoriesApi.runs(runsFor!.id),
    enabled: runsFor !== null,
  });

  const create = useMutation({
    mutationFn: () =>
      repositoriesApi.create({
        name: form.name,
        type: form.type,
        base_path: form.base_path,
        is_active: true,
        config: {
          cron_expression: form.cron_expression,
          semantic_threshold: form.semantic_threshold,
          auto_quarantine: form.auto_quarantine,
        },
      }),
    onSuccess: (repo) => {
      toast.success(t('repositories.toast.created'), repo.name);
      setShowForm(false);
      setForm(EMPTY_FORM);
      qc.invalidateQueries({ queryKey: ['repositories'] });
    },
    onError: (e: any) => toast.error(t('repositories.toast.createError'), e?.response?.data?.detail ?? ''),
  });

  const scan = useMutation({
    mutationFn: (id: number) => repositoriesApi.scan(id, true),
    onSuccess: (res) => {
      toast.success(
        t('repositories.toast.scanDone'),
        t('repositories.toast.scanProcessed', { n: res.files_processed ?? 0, status: res.status }),
      );
      qc.invalidateQueries({ queryKey: ['repositories'] });
      qc.invalidateQueries({ queryKey: ['files'] });
      qc.invalidateQueries({ queryKey: ['findings'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
    },
    onError: () => toast.error(t('repositories.toast.scanError')),
  });

  const toggleActive = useMutation({
    mutationFn: (repo: Repository) => repositoriesApi.update(repo.id, { is_active: !repo.is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['repositories'] }),
    onError: () => toast.error(t('repositories.toast.updateError')),
  });

  return (
    <div className="space-y-5">
      <PageHeader
        title={t('repositories.title')}
        subtitle={t('repositories.subtitle')}
        actions={
          <Can permission="repository:write">
            <button type="button" className="btn-primary" onClick={() => setShowForm(true)}>
              <Plus className="h-4 w-4" />
              {t('repositories.new')}
            </button>
          </Can>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
        {(repos.data ?? []).map((repo) => {
          const Icon = TYPE_ICON[repo.type] ?? Server;
          return (
            <div key={repo.id} className="card card-hoverable p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-600 dark:bg-brand-500/10 dark:text-brand-300">
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <p className="font-semibold text-slate-800 dark:text-slate-100">{repo.name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {t(`repositories.type.${repo.type}`)}
                    </p>
                  </div>
                </div>
                <Badge
                  className={
                    repo.is_active
                      ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300'
                      : 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                  }
                >
                  {repo.is_active ? t('common.active') : t('repositories.paused')}
                </Badge>
              </div>

              <p className="mt-3 truncate font-mono text-xs text-slate-500 dark:text-slate-400" title={repo.base_path}>
                {repo.base_path}
              </p>

              <div className="mt-3 flex flex-wrap gap-3 text-[11px] text-slate-500 dark:text-slate-400">
                <span>
                  {t('repositories.cron')}: <b className="font-mono">{repo.config?.cron_expression ?? '—'}</b>
                </span>
                <span>
                  {t('repositories.threshold')}: <b>{repo.config?.semantic_threshold ?? '—'}</b>
                </span>
                <span>
                  {t('repositories.autoQuarantine')}:{' '}
                  <b>{repo.config?.auto_quarantine ? t('common.yes') : t('common.no')}</b>
                </span>
              </div>

              <div className="mt-4 flex flex-wrap items-center gap-2">
                <Can permission="repository:write">
                  <button
                    type="button"
                    className="btn-primary px-3 py-1.5 text-xs"
                    disabled={scan.isPending}
                    onClick={() => scan.mutate(repo.id)}
                  >
                    {scan.isPending && scan.variables === repo.id ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Play className="h-3.5 w-3.5" />
                    )}
                    {t('repositories.scanNow')}
                  </button>
                </Can>
                <button
                  type="button"
                  className="btn-secondary px-3 py-1.5 text-xs"
                  onClick={() => setRunsFor(repo)}
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  {t('repositories.history')}
                </button>
                <Can permission="repository:write">
                  <button
                    type="button"
                    className="btn-ghost px-3 py-1.5 text-xs"
                    onClick={() => toggleActive.mutate(repo)}
                  >
                    {repo.is_active ? t('repositories.pause') : t('repositories.activate')}
                  </button>
                </Can>
              </div>
            </div>
          );
        })}

        {repos.isLoading && (
          <div className="card p-10 text-center text-sm text-slate-500">{t('repositories.loading')}</div>
        )}
        {!repos.isLoading && (repos.data ?? []).length === 0 && (
          <div className="card p-10 text-center text-sm text-slate-500 lg:col-span-2 2xl:col-span-3">
            {t('repositories.empty')}
          </div>
        )}
      </div>

      {showForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="card w-full max-w-lg animate-fade-in p-6">
            <h3 className="text-lg font-semibold text-slate-900 dark:text-white">{t('repositories.form.title')}</h3>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{t('repositories.form.subtitle')}</p>

            <div className="mt-5 space-y-4">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {t('repositories.form.name')}
                </label>
                <input
                  className="input"
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder={t('repositories.form.namePlaceholder')}
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                    {t('repositories.form.type')}
                  </label>
                  <select
                    className="input"
                    value={form.type}
                    onChange={(e) => setForm({ ...form, type: e.target.value })}
                  >
                    <option value="local">{t('repositories.type.local')}</option>
                    <option value="smb">{t('repositories.type.smb')}</option>
                    <option value="gdrive">{t('repositories.type.gdrive')}</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                    {t('repositories.form.cron')}
                  </label>
                  <input
                    className="input font-mono"
                    value={form.cron_expression}
                    onChange={(e) => setForm({ ...form, cron_expression: e.target.value })}
                  />
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {t('repositories.form.basePath')}
                </label>
                <input
                  className="input font-mono"
                  value={form.base_path}
                  onChange={(e) => setForm({ ...form, base_path: e.target.value })}
                  placeholder={t('repositories.form.basePathPlaceholder')}
                />
              </div>

              <div className="grid grid-cols-2 items-end gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                    {t('repositories.form.threshold')}
                  </label>
                  <input
                    type="number"
                    step="0.05"
                    min="0"
                    max="1"
                    className="input"
                    value={form.semantic_threshold}
                    onChange={(e) => setForm({ ...form, semantic_threshold: Number(e.target.value) })}
                  />
                </div>
                <label className="flex items-center gap-2 pb-2 text-sm text-slate-600 dark:text-slate-300">
                  <input
                    type="checkbox"
                    className="h-4 w-4 rounded border-slate-300 accent-brand-600"
                    checked={form.auto_quarantine}
                    onChange={(e) => setForm({ ...form, auto_quarantine: e.target.checked })}
                  />
                  {t('repositories.form.autoQuarantine')}
                </label>
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-2">
              <button type="button" className="btn-secondary" onClick={() => setShowForm(false)}>
                {t('common.cancel')}
              </button>
              <button
                type="button"
                className="btn-primary"
                disabled={!form.name || !form.base_path || create.isPending}
                onClick={() => create.mutate()}
              >
                {create.isPending && <Loader2 className="h-4 w-4 animate-spin" />}
                {t('repositories.form.create')}
              </button>
            </div>
          </div>
        </div>
      )}

      {runsFor && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="card w-full max-w-2xl animate-fade-in p-6">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-lg font-semibold text-slate-900 dark:text-white">{t('repositories.runs.title')}</h3>
                <p className="text-sm text-slate-500 dark:text-slate-400">{runsFor.name}</p>
              </div>
              <button type="button" className="btn-secondary" onClick={() => setRunsFor(null)}>
                {t('common.close')}
              </button>
            </div>
            <div className="mt-4 max-h-[60vh] overflow-y-auto">
              <DataTable<ScanRun>
                data={runs.data ?? []}
                loading={runs.isLoading}
                rowKey={(r) => r.id}
                emptyMessage={t('repositories.runs.empty')}
                columns={[
                  { key: 'id', header: '#', accessor: (r) => r.id },
                  {
                    key: 'started_at',
                    header: t('repositories.runs.start'),
                    accessor: (r) => r.started_at,
                    render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.started_at)}</span>,
                  },
                  {
                    key: 'finished_at',
                    header: t('repositories.runs.end'),
                    accessor: (r) => r.finished_at ?? '',
                    render: (r) => <span className="whitespace-nowrap text-xs">{formatDateTime(r.finished_at)}</span>,
                  },
                  { key: 'files_processed', header: t('repositories.runs.files'), accessor: (r) => r.files_processed },
                  {
                    key: 'status',
                    header: t('common.status'),
                    accessor: (r) => r.status,
                    render: (r) => (
                      <Badge
                        className={
                          r.status === 'completed'
                            ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300'
                            : 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300'
                        }
                      >
                        {r.status}
                      </Badge>
                    ),
                  },
                ]}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
