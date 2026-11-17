import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuthStore } from '@/store/authStore';
import { hasPermission, Permission } from '@/lib/permissions';

interface Props { permission?: Permission; anyOf?: Permission[] }

export function ProtectedRoute({ permission, anyOf }: Props) {
  const user = useAuthStore((s) => s.user);
  const location = useLocation();
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />;
  const roles = (user.roles ?? []) as any[];
  const ok = permission
    ? hasPermission({ roles, isSuperadmin: user.isSuperadmin }, permission)
    : anyOf
      ? anyOf.some((p) => hasPermission({ roles, isSuperadmin: user.isSuperadmin }, p))
      : true;
  if (!ok) return <Navigate to="/403" replace />;
  return <Outlet />;
}
