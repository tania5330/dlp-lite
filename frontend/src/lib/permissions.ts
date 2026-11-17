export type Role = 'administrador' | 'analista_soc' | 'auditor';

export type Permission =
  | 'file:read' | 'finding:read' | 'finding:write' | 'finding:dismiss'
  | 'remediation:execute' | 'remediation:read'
  | 'report:read' | 'report:export'
  | 'repository:read' | 'repository:write'
  | 'user:read' | 'user:write' | 'role:read' | 'role:write'
  | 'audit:read' | 'audit:export'
  | 'org:read' | 'org:write' | 'flag:read' | 'flag:write';

export const ROLE_PERMISSIONS: Record<Role, Permission[]> = {
  administrador: [
    'file:read','finding:read','finding:write','finding:dismiss',
    'remediation:execute','remediation:read','report:read','report:export',
    'repository:read','repository:write','user:read','user:write',
    'role:read','role:write','audit:read','audit:export',
    'org:read','org:write','flag:read','flag:write',
  ],
  analista_soc: [
    'file:read','finding:read','finding:write','finding:dismiss',
    'remediation:execute','remediation:read','report:read','report:export',
    'repository:read','audit:read','org:read','flag:read',
  ],
  auditor: [
    'file:read','finding:read','remediation:read','report:read','report:export',
    'repository:read','user:read','role:read','audit:read','audit:export',
    'org:read','flag:read',
  ],
};

export function hasPermission(
  user: { roles: Role[]; isSuperadmin?: boolean } | null,
  permission: Permission,
): boolean {
  if (!user) return false;
  if (user.isSuperadmin) return true;
  return user.roles.some((r) => ROLE_PERMISSIONS[r]?.includes(permission));
}
