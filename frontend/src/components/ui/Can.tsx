import { ReactNode } from 'react';
import { useAuthStore } from '@/store/authStore';
import { hasPermission, Permission } from '@/lib/permissions';

interface CanProps {
  permission?: Permission;
  anyOf?: Permission[];
  fallback?: ReactNode;
  children: ReactNode;
}

export function Can({ permission, anyOf, fallback = null, children }: CanProps) {
  const user = useAuthStore((s) => s.user);
  const roles = (user?.roles ?? []) as any[];
  const ok = permission
    ? hasPermission({ roles, isSuperadmin: user?.isSuperadmin }, permission)
    : anyOf
      ? anyOf.some((p) => hasPermission({ roles, isSuperadmin: user?.isSuperadmin }, p))
      : true;
  return <>{ok ? children : fallback}</>;
}
