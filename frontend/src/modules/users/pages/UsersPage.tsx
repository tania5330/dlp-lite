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

const ROLE_LABEL: Record<string, string> = {
  administrador: 'Administrador',
  analista_soc: 'Analista SOC',
  auditor: 'Auditor',
};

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
      toast.success('Usuario creado', u.email);
      setShowForm(false);
      setForm({ email: '', username: '', password: '', roles: ['analista_soc'], organization_id: currentOrg?.id ?? null });
      qc.invalidateQueries({ queryKey: ['users'] });
    },
    onError: (e: any) => toast.error('No se pudo crear el usuario', e?.response?.data?.detail?.message ?? ''),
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
        title="Usuarios y roles"
        subtitle="Control de acceso basado en roles (RBAC): administrador, analista SOC y auditor."
        actions={
          <Can permission="user:write">
            <button type="button" className="btn-primary" onClick={() => setShowForm(true)}>
              <UserPlus className="h-4 w-4" />
              Nuevo usuario
            </button>
          </Can>
        }
      />

      <DataTable<UserItem>
        data={users.data ?? []}
        loading={users.isLoading}
        rowKey={(r) => r.id}
        emptyMessage="No hay usuarios registrados."
        columns={[
          { key: 'username', header: 'Usuario', accessor: (r) => r.username },
          { key: 'email', header: 'Correo', accessor: (r) => r.email },
          {
            key: 'roles',
            header: 'Roles',
            render: (r) => (
              <div className="flex flex-wrap gap-1.5">
                {r.roles.length === 0 && <span className="text-xs text-slate-400">sin rol</span>}
                {r.roles.map((role) => (
                  <Badge key={role} className={ROLE_CLASS[role] ?? 'bg-slate-100 text-slate-600'}>
                    {ROLE_LABEL[role] ?? role}
                  </Badge>
                ))}
              </div>
            ),
          },
          {
            key: 'organization_id',
            header: 'Organización',
            accessor: (r) => r.organization_id ?? 0,
            render: (r) => orgs.find((o) => o.id === r.organization_id)?.name ?? '—',
          },
          {
            key: 'is_active',
            header: 'Estado',
            accessor: (r) => String(r.is_active),
            render: (r) => (
              <Badge
                className={
                  r.is_active
                    ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300'
                    : 'bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-300'
                }
              >
                {r.is_active ? 'Activo' : 'Inactivo'}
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
              <h3 className="text-lg font-semibold text-slate-900 dark:text-white">Nuevo usuario</h3>
            </div>

            <div className="mt-5 space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                    Usuario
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
                    Organización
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
                  Correo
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
                  Contraseña
                </label>
                <input
                  type="password"
                  className="input"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  placeholder="Mínimo 12 caracteres"
                />
              </div>

              <div>
                <label className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  Roles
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
                        {ROLE_LABEL[role]}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            <div className="mt-6 flex justify-end gap-2">
              <button type="button" className="btn-secondary" onClick={() => setShowForm(false)}>
                Cancelar
              </button>
              <button
                type="button"
                className="btn-primary"
                disabled={!form.email || !form.username || !form.password || form.roles.length === 0 || create.isPending}
                onClick={() => create.mutate()}
              >
                {create.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                Crear usuario
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
