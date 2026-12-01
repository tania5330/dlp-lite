import { NavLink } from 'react-router-dom';
import {
  AlertTriangle,
  BarChart3,
  FileText,
  LayoutDashboard,
  ScrollText,
  Server,
  ShieldCheck,
  Shield,
  Users,
} from 'lucide-react';
import { useAuthStore } from '@/store/authStore';
import { hasPermission, Permission, Role } from '@/lib/permissions';
import { cn } from '@/lib/cn';
import { useT } from '@/lib/i18n';

interface NavItem {
  to: string;
  labelKey: string;
  icon: typeof Shield;
  permission?: Permission;
}

const MONITORING: NavItem[] = [
  { to: '/', labelKey: 'nav.dashboard', icon: LayoutDashboard },
  { to: '/findings', labelKey: 'nav.findings', icon: AlertTriangle, permission: 'finding:read' },
  { to: '/files', labelKey: 'nav.files', icon: FileText, permission: 'file:read' },
  { to: '/remediation', labelKey: 'nav.remediation', icon: ShieldCheck, permission: 'remediation:read' },
  { to: '/reports', labelKey: 'nav.reports', icon: BarChart3, permission: 'report:read' },
  { to: '/audit', labelKey: 'nav.audit', icon: ScrollText, permission: 'audit:read' },
  { to: '/repositories', labelKey: 'nav.repositories', icon: Server, permission: 'repository:read' },
];

const ADMIN: NavItem[] = [
  { to: '/users', labelKey: 'nav.users', icon: Users, permission: 'user:read' },
];

function Section({ title, items, visible }: { title: string; items: NavItem[]; visible: boolean }) {
  const t = useT();
  if (!visible) return null;
  return (
    <>
      <div className="px-3 pb-2 pt-4 text-[11px] font-semibold uppercase tracking-wider text-slate-400 dark:text-slate-500">
        {title}
      </div>
      {items.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.to === '/'}
          className={({ isActive }) =>
            cn(
              'flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors',
              isActive
                ? 'bg-brand-600 text-white shadow-sm shadow-brand-500/30'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white',
            )
          }
        >
          <item.icon className="h-4 w-4 shrink-0" />
          <span>{t(item.labelKey)}</span>
        </NavLink>
      ))}
    </>
  );
}

export function Sidebar() {
  const user = useAuthStore((s) => s.user);
  const roles = (user?.roles ?? []) as Role[];
  const t = useT();

  const allowed = (i: NavItem) =>
    !i.permission || hasPermission({ roles, isSuperadmin: user?.isSuperadmin }, i.permission);

  const monitoring = MONITORING.filter(allowed);
  const admin = ADMIN.filter(allowed);

  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
      <div className="flex h-16 items-center gap-3 border-b border-slate-100 px-6 dark:border-slate-800">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-md shadow-brand-500/20">
          <Shield className="h-5 w-5" />
        </div>
        <div>
          <span className="font-bold tracking-tight text-slate-900 dark:text-white">DLP-Lite</span>
          <span className="ml-1.5 rounded bg-brand-50 px-1.5 py-0.5 text-[10px] font-semibold text-brand-700 dark:bg-brand-500/15 dark:text-brand-300">
            v2.0
          </span>
        </div>
      </div>

      <nav className="flex-1 space-y-1.5 overflow-y-auto p-4">
        <Section title={t('nav.sectionMonitoring')} items={monitoring} visible={monitoring.length > 0} />
        <Section title={t('nav.sectionAdmin')} items={admin} visible={admin.length > 0} />
      </nav>

      <div className="border-t border-slate-100 p-4 dark:border-slate-800">
        <div className="rounded-xl border border-slate-100 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-800/50">
          <div className="flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse-dot" />
            <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">{t('sidebar.engineActive')}</span>
          </div>
          <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">{t('sidebar.engineSubtitle')}</p>
        </div>
      </div>
    </aside>
  );
}
