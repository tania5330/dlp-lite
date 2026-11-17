import { useAuthStore } from '@/store/authStore';
import { hasPermission, Permission, Role } from '@/lib/permissions';

export function usePermissions() {
  const user = useAuthStore((s) => s.user);
  const roles = (user?.roles ?? []) as Role[];
  return {
    hasPermission: (perm: Permission) => hasPermission({ roles, isSuperadmin: user?.isSuperadmin }, perm),
    isSuperadmin: !!user?.isSuperadmin,
    roles,
  };
}
