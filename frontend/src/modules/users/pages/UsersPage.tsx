import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Loader2, Plus, ShieldCheck, UserPlus } from 'lucide-react';
import { usersApi, UserItem } from '@/api/users.api';
import { DataTable } from '@/components/ui/DataTable';
import { Badge } from '@/components/ui/Badges';
import { PageHeader } from '@/components/ui/PageHeader';
import { Can } from '@/components/ui/Can';
import { useToast } from '@/contexts/ToastContext';
import { useOrganization } from '@/contexts/OrganizationContext';
import { useT } from '@/lib/i18n';

const ROLE_CLASS: Record<string, string> = {
  administrador: 'bg-purple-100 text-purple-700 dark:bg-purple-500/15 dark:text-purple-300',
  analista_soc: 'bg-brand-100 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300',
  auditor: 'bg-amber-100 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300',
};

const ROLES = ['administrador', 'analista_soc', 'auditor'];

interface FormState {
  email: string;
  username: string;
  password: string;
  roles: string[];
  organization_id: number | null;
}

export function UsersPage() {
  const t = useT();
  const qc = useQueryClient();
  const toast = useToast();
  const { orgs, currentOrg } = useOrganization();
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState<FormState>({
    email: '',
    username: '',
    password: '',
    roles: ['analista_soc'],
    organization_id: currentOrg?.id ?? null,
  });

  const users = useQuery({ queryKey: ['users'], queryFn: usersApi.list });

  const create = useMutation({
    mutationFn: () => usersApi.create(form),
    onSuccess: (u) => {
      toast.success(t('users.toast.created'), u.email);
      setShowForm(false);
      setForm({ email: '', username: '', password: '', roles: ['analista_soc'], organization_id: currentOrg?.id ?? null });
      qc.invalidateQueries({ queryKey: ['users'] });
    },
    onError: (e: any) =>
      toast.error(t('users.toast.createError'), e?.response?.data?.detail?.message ?? ''),
  });

  const toggleRole = (role: string) => {
    setForm((f) => ({
      ...f,
      roles: f.roles.includes(role) ? f.roles.filter((r) => r !== role) : [...f.roles, role],
    }));
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title={t('users.title')}
        subtitle={t('users.subtitle')}
        actions={
          <Can permission="user:write">
            <button type="button" className="btn-primary" onClick={() => setShowForm(true)}>
              <UserPlus className="h-4 w-4" />
              {t('users.new')}
            </button>
          </Can>
        }
      />

      <DataTable<UserItem>
        data={users.data ?? []}
        loading={users.isLoading}
        rowKey={(r) => r.id}
        emptyMessage={t('common.empty')}
        columns={[
          { key: 'username', header: t('users.col.user'), accessor: (r) => r.username },
          { key: 'email', header: t('users.col.email'), accessor: (r) => r.email },
          {
            key: 'roles',
            header: t('users.col.roles'),
            render: (r) => (
              <div className="flex flex-wrap gap-1.5">
                {r.roles.length === 0 && <span className="text-xs text-slate-400">{t('users.noRole')}</span>}
                {r.roles.map((role) => (
                  <Badge key={role} className={ROLE_CLASS[role] ?? 'bg-slate-100 text-slate-600'}>
                    {t(`users.role.${role}`)}
                  </Badge>
                ))}
              </div>
            ),
          },
          {
            key: 'organization_id',
            header: t('users.col.organization'),
            accessor: (r) => r.organization_id ?? 0,
            render: (r) => orgs.find((o) => o.id === r.organization_id)?.name ?? '—',
          },
          {
            key: 'is_active',
            header: t('users.col.status'),
            accessor: (r) => String(r.is_active),
            render: (r) => (
              <Badge
                className={
                  r.is_active
                    ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300'
                    : 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                }
              >
                {r.is_active ? t('common.active') : t('common.inactive')}
              </Badge>
            ),
          },
        ]}
      />

      {showForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="card w-full max-w-lg animate-fade-in p-6">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-brand-600" />
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white">{t('users.form.title')}</h3>
            </div>

            <div className="mt-5 space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                    {t('users.form.user')}
                  </label>
                  <input
                    className="input"
                    value={form.username}
                    onChange={(e) => setForm({ ...form, username: e.target.value })}
                    placeholder="jperez"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                    {t('users.form.organization')}
                  </label>
                  <select
                    className="input"
                    value={form.organization_id ?? ''}
                    onChange={(e) => setForm({ ...form, organization_id: e.target.value ? Number(e.target.value) : null })}
                  >
                    <option value="">—</option>
                    {orgs.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {t('users.form.email')}
                </label>
                <input
                  type="email"
                  className="input"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  placeholder="usuario@empresa.com"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {t('users.form.password')}
                </label>
                <input
                  type="password"
                  className="input"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  placeholder={t('users.form.passwordPlaceholder')}
                />
              </div>

              <div>
                <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  {t('users.form.roles')}
                </label>
                <div className="flex flex-wrap gap-2">
                  {ROLES.map((role) => {
                    const active = form.roles.includes(role);
                    return (
                      <button
                        key={role}
                        type="button"
                        onClick={() => toggleRole(role)}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                          active
                            ? 'border-brand-500 bg-brand-50 text-brand-700 dark:bg-brand-500/15 dark:text-brand-300'
                            : 'border-slate-200 text-slate-500 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800'
                        }`}
                      >
                        {t(`users.role.${role}`)}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-2">
              <button type="button" className="btn-secondary" onClick={() => setShowForm(false)}>
                {t('common.cancel')}
              </button>
              <button
                type="button"
                className="btn-primary"
                disabled={!form.email || !form.username || !form.password || form.roles.length === 0 || create.isPending}
                onClick={() => create.mutate()}
              >
                {create.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                {t('users.form.create')}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
