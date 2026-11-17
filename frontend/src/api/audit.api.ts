import { client } from './client';

export interface AuditEntry {
  id: number;
  user_id: number | null;
  module: string | null;
  action: string;
  method: string | null;
  path: string | null;
  username: string | null;
  status_code: number | null;
  ip: string | null;
  request_id: string | null;
  duration_ms: number | null;
  error: string | null;
  created_at: string | null;
}

export interface AuditListParams {
  page?: number;
  size?: number;
  module?: string;
  action?: string;
  username?: string;
}

export const auditApi = {
  async list(params: AuditListParams) {
    const { data } = await client.get('/audit', { params });
    return data as { items: AuditEntry[]; total: number };
  },
  async verify() {
    const { data } = await client.get('/audit/verify');
    return data as { ok: boolean; failed_id: number | null; entries: number };
  },
};
