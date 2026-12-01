import { useT } from '@/lib/i18n';

interface Props {
  page: number;
  size: number;
  total: number;
  onChange: (page: number) => void;
}

export function Pagination({ page, size, total, onChange }: Props) {
  const t = useT();
  const pages = Math.max(1, Math.ceil(total / size));
  if (total === 0) return null;
  const from = (page - 1) * size + 1;
  const to = Math.min(page * size, total);

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
      <p className="text-xs text-slate-500 dark:text-slate-400">
        {t('common.showing', { from, to, total })}
      </p>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="btn-secondary px-3 py-1.5 text-xs"
          disabled={page <= 1}
          onClick={() => onChange(page - 1)}
        >
          {t('common.prev')}
        </button>
        <span className="text-xs text-slate-500 dark:text-slate-400">
          {t('common.pageOf', { page, pages })}
        </span>
        <button
          type="button"
          className="btn-secondary px-3 py-1.5 text-xs"
          disabled={page >= pages}
          onClick={() => onChange(page + 1)}
        >
          {t('common.next')}
        </button>
      </div>
    </div>
  );
}
