import { ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { SEVERITY_CLASS, STATUS_CLASS } from '@/lib/severity';
import { useT } from '@/lib/i18n';

export function Badge({ className, children }: { className?: string; children: ReactNode }) {
  return <span className={cn('badge', className)}>{children}</span>;
}

export function SeverityBadge({ severity }: { severity: string }) {
  const t = useT();
  return (
    <Badge className={cn(SEVERITY_CLASS[severity] ?? 'bg-slate-100 text-slate-600')}>
      {t(`severity.${severity}`)}
    </Badge>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const t = useT();
  return (
    <Badge className={cn(STATUS_CLASS[status] ?? 'bg-slate-100 text-slate-600')}>
      {t(`status.${status}`)}
    </Badge>
  );
}
