import { Outlet } from 'react-router-dom';
import { Building2, Languages, LogOut, Moon, Sun, UserCircle2 } from 'lucide-react';
import { Sidebar } from './Sidebar';
import { ChatWidget } from '@/components/chat/ChatWidget';
import { useAuthStore } from '@/store/authStore';
import { useTheme } from '@/contexts/ThemeContext';
import { useOrganization } from '@/contexts/OrganizationContext';
import { useI18n, Locale } from '@/lib/i18n';

export function AppLayout() {
  const logout = useAuthStore((s) => s.logout);
  const setOrganizationId = useAuthStore((s) => s.setOrganizationId);
  const user = useAuthStore((s) => s.user);
  const { theme, toggle } = useTheme();
  const { orgs, currentOrg, setCurrentOrg } = useOrganization();
  const { t, locale, setLocale } = useI18n();

  const handleOrgChange = (id: number) => {
    const org = orgs.find((o) => o.id === id);
    if (org) {
      setCurrentOrg(org);
      setOrganizationId(org.id);
    }
  };

  return (
    <div className="flex h-full bg-slate-50 dark:bg-slate-950">
      <Sidebar />
      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-16 items-center justify-between gap-4 border-b border-slate-200 bg-white px-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
            <Building2 className="h-4 w-4" />
            {orgs.length > 0 ? (
              <select
                value={currentOrg?.id ?? ''}
                onChange={(e) => handleOrgChange(Number(e.target.value))}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-sm font-medium text-slate-700 outline-none focus:border-brand-500 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              >
                {orgs.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.name}
                  </option>
                ))}
              </select>
            ) : (
              <span className="font-medium">{currentOrg?.name ?? t('header.noOrg')}</span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <label className="sr-only" htmlFor="locale-select">
              {t('header.language')}
            </label>
            <div className="flex items-center gap-1 rounded-lg border border-slate-200 pl-2 dark:border-slate-700">
              <Languages className="h-4 w-4 text-slate-400" />
              <select
                id="locale-select"
                value={locale}
                onChange={(e) => setLocale(e.target.value as Locale)}
                title={t('header.language')}
                className="bg-transparent py-1.5 pr-2 text-sm font-medium text-slate-600 outline-none dark:text-slate-300"
              >
                <option value="es">{t('header.spanish')}</option>
                <option value="en">{t('header.english')}</option>
              </select>
            </div>

            <button
              type="button"
              onClick={toggle}
              title={theme === 'dark' ? t('header.lightMode') : t('header.darkMode')}
              className="btn-ghost h-9 w-9 rounded-lg p-0"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <div className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-1.5 dark:border-slate-700">
              <UserCircle2 className="h-4 w-4 text-slate-400" />
              <div className="leading-tight">
                <p className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                  {user?.username ?? '—'}
                </p>
                <p className="text-[10px] uppercase tracking-wide text-slate-400">
                  {(user?.roles ?? []).join(' · ') || '—'}
                </p>
              </div>
            </div>

            <button type="button" onClick={logout} className="btn-secondary">
              <LogOut className="h-4 w-4" />
              {t('header.logout')}
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-6">
          <div className="mx-auto w-full max-w-[1400px] animate-fade-in space-y-6">
            <Outlet />
          </div>
        </main>
      </div>

      <ChatWidget />
    </div>
  );
}
