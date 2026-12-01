import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Download, FileSpreadsheet, FileText, FileType2, Loader2, Plus } from 'lucide-react';
import { reportsApi, ReportKind } from '@/api/reports.api';
import { PageHeader } from '@/components/ui/PageHeader';
import { Badge } from '@/components/ui/Badges';
import { Can } from '@/components/ui/Can';
import { useToast } from '@/contexts/ToastContext';
import { saveBlob } from '@/lib/export';
import { formatDateTime } from '@/lib/severity';
import { useT } from '@/lib/i18n';

const KINDS: { id: ReportKind; labelKey: string; descKey: string; icon: typeof FileText }[] = [
  { id: 'pdf', labelKey: 'reports.kind.pdfLabel', descKey: 'reports.kind.pdfDesc', icon: FileText },
  { id: 'word', labelKey: 'reports.kind.wordLabel', descKey: 'reports.kind.wordDesc', icon: FileType2 },
  { id: 'excel', labelKey: 'reports.kind.excelLabel', descKey: 'reports.kind.excelDesc', icon: FileSpreadsheet },
];

const STATUS_CLASS: Record<string, string> = {
  ready: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300',
  processing: 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300',
  error: 'bg-red-100 text-red-700 dark:bg-red-500/15 dark:text-red-300',
};

const EXT: Record<string, string> = { pdf: 'pdf', word: 'docx', excel: 'xlsx' };

export function ReportsPage() {
  const t = useT();
  const [kind, setKind] = useState<ReportKind>('pdf');
  const qc = useQueryClient();
  const toast = useToast();

  const reports = useQuery({ queryKey: ['reports'], queryFn: reportsApi.list });

  const create = useMutation({
    mutationFn: () => reportsApi.create(kind, {}),
    onSuccess: (r) => {
      toast.success(t('reports.toast.generated'), t('reports.toast.statusLabel', { status: r.status }));
      qc.invalidateQueries({ queryKey: ['reports'] });
    },
    onError: () => toast.error(t('reports.toast.generateError')),
  });

  const download = useMutation({
    mutationFn: async (id: string) => {
      const blob = await reportsApi.download(id);
      const item = (reports.data?.items ?? []).find((r) => r.id === id);
      saveBlob(blob, `dlp-informe-${item?.kind ?? 'reporte'}-${id.slice(0, 8)}.${EXT[item?.kind ?? 'pdf'] ?? 'bin'}`);
    },
    onSuccess: () => toast.success(t('reports.toast.downloadStarted')),
    onError: () => toast.error(t('reports.toast.downloadError')),
  });

  const items = reports.data?.items ?? [];

  return (
    <div className="space-y-5">
      <PageHeader title={t('reports.title')} subtitle={t('reports.subtitle')} />

      <div className="grid gap-4 md:grid-cols-3">
        {KINDS.map((k) => {
          const active = kind === k.id;
          return (
            <button
              key={k.id}
              type="button"
              onClick={() => setKind(k.id)}
              className={`card card-hoverable p-5 text-left transition ${
                active ? 'ring-2 ring-brand-500' : ''
              }`}
            >
              <div className="flex items-center gap-3">
                <div
                  className={`flex h-10 w-10 items-center justify-center rounded-xl ${
                    active
                      ? 'bg-brand-600 text-white'
                      : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-300'
                  }`}
                >
                  <k.icon className="h-5 w-5" />
                </div>
                <div>
                  <p className="text-sm font-semibold text-slate-800 dark:text-slate-100">{t(k.labelKey)}</p>
                  <p className="text-xs text-slate-500 dark:text-slate-400">{t(k.descKey)}</p>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      <Can permission="report:read">
        <button
          type="button"
          className="btn-primary"
          disabled={create.isPending}
          onClick={() => create.mutate()}
        >
          {create.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
          {t('reports.generate')}
        </button>
      </Can>

      <div className="card overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-3 dark:border-slate-800">
          <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-100">{t('reports.history')}</h3>
        </div>
        {reports.isLoading ? (
          <p className="p-8 text-center text-sm text-slate-500">{t('reports.loading')}</p>
        ) : items.length === 0 ? (
          <p className="p-8 text-center text-sm text-slate-500">{t('reports.empty')}</p>
        ) : (
          <ul className="divide-y divide-slate-100 dark:divide-slate-800">
            {items.map((r) => (
              <li key={r.id} className="flex items-center justify-between gap-4 px-5 py-3.5">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-medium capitalize text-slate-700 dark:text-slate-200">{r.kind}</span>
                    <Badge className={STATUS_CLASS[r.status] ?? 'bg-slate-100 text-slate-600'}>
                      {t(`status.${r.status}`)}
                    </Badge>
                  </div>
                  <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">
                    {formatDateTime(r.created_at)}
                    {r.error ? ` · ${r.error}` : ''}
                  </p>
                </div>
                <button
                  type="button"
                  className="btn-secondary shrink-0 px-3 py-1.5 text-xs"
                  disabled={r.status !== 'ready' || download.isPending}
                  onClick={() => download.mutate(r.id)}
                >
                  <Download className="h-3.5 w-3.5" />
                  {t('reports.download')}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
