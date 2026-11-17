import { ReactNode } from 'react';
import { cn } from '@/lib/cn';
import { SEVERITY_CLASS, SEVERITY_LABEL, STATUS_CLASS, STATUS_LABEL } from '@/lib/severity';

export function Badge({ className, children }: { className?: string; children: ReactNode }) {
  return <span className={cn('badge', className)}>{children}</span>;
}

export function SeverityBadge({ severity }: { severity: string }) {
  return (
    <Badge className={cn(SEVERITY_CLASS[severity] ?? 'bg-slate-100 text-slate-600')}>
      {SEVERITY_LABEL[severity] ?? severity}
    </Badge>
  );
}

export function StatusBadge({ status }: { status: string }) {
  return (
    <Badge className={cn(STATUS_CLASS[status] ?? 'bg-slate-100 text-slate-600')}>
      {STATUS_LABEL[status] ?? status}
    </Badge>
  );
}
