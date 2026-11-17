import { client } from './client';

export const authApi = {
  async login(email: string, password: string) {
    const { data } = await client.post('/auth/login', { email, password });
    return data;
  },
  async refresh() {
    const { data } = await client.post('/auth/refresh', {
      refreshToken: localStorage.getItem('dlp.refresh') ?? '',
    });
    return data;
  },
  async logout() {
    try { await client.post('/auth/logout'); } catch { /* ignore */ }
  },
};
