import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { authApi } from '@/api/auth.api';

interface AuthUser {
  id: number;
  email: string;
  username: string;
  roles: string[];
  organizationId: number | null;
  isSuperadmin?: boolean;
}

interface AuthState {
  user: AuthUser | null;
  accessToken: string | null;
  organizationId: number | null;
  login: (email: string, password: string) => Promise<void>;
  refresh: () => Promise<string | null>;
  logout: () => void;
  setOrganizationId: (id: number) => void;
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      user: null,
      accessToken: null,
      organizationId: null,
      async login(email, password) {
        const { user, accessToken, refreshToken, organizationId } = await authApi.login(email, password);
        localStorage.setItem('dlp.refresh', refreshToken);
        set({ user, accessToken, organizationId: organizationId ?? user.organizationId });
      },
      async refresh() {
        try {
          const { accessToken } = await authApi.refresh();
          set({ accessToken });
          return accessToken;
        } catch {
          set({ user: null, accessToken: null });
          return null;
        }
      },
      logout() {
        localStorage.removeItem('dlp.refresh');
        void authApi.logout();
        set({ user: null, accessToken: null, organizationId: null });
      },
      setOrganizationId(id) { set({ organizationId: id }); },
    }),
    {
      name: 'dlp.auth',
      partialize: (s) => ({
        user: s.user,
        accessToken: s.accessToken,
        organizationId: s.organizationId,
      }),
    },
  ),
);
