import { createContext, useContext, useEffect, useState, ReactNode } from 'react';
import { useAuthStore } from '@/store/authStore';
import { client } from '@/api/client';

interface Organization { id: number; name: string; slug: string; }

interface OrgContextValue {
  orgs: Organization[];
  currentOrg: Organization | null;
  setCurrentOrg: (org: Organization) => void;
}

const OrgContext = createContext<OrgContextValue | null>(null);
const STORAGE_KEY = 'dlp.currentOrgId';

export function OrganizationProvider({ children }: { children: ReactNode }) {
  const user = useAuthStore((s) => s.user);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [currentOrg, setCurrentOrgState] = useState<Organization | null>(null);

  useEffect(() => {
    if (!user) return;
    client.get('/organizations').then(({ data }) => {
      setOrgs(data);
      const stored = Number(localStorage.getItem(STORAGE_KEY));
      const found = data.find((o: Organization) => o.id === stored)
        ?? data.find((o: Organization) => o.id === user.organizationId)
        ?? data[0];
      if (found) setCurrentOrgState(found);
    }).catch(() => {});
  }, [user]);

  const setCurrentOrg = (org: Organization) => {
    localStorage.setItem(STORAGE_KEY, String(org.id));
    setCurrentOrgState(org);
  };

  return (
    <OrgContext.Provider value={{ orgs, currentOrg, setCurrentOrg }}>
      {children}
    </OrgContext.Provider>
  );
}

export function useOrganization() {
  const ctx = useContext(OrgContext);
  if (!ctx) throw new Error('useOrganization requiere OrganizationProvider');
  return ctx;
}
