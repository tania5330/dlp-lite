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
  date_from?: string;
  date_to?: string;
  only_errors?: boolean;
}

export interface AuditActivityRow {
  username: string;
  actions: number;
  logins: number;
  errors: number;
  last_access: string | null;
}

export interface ActivityParams {
  date_from?: string;
  date_to?: string;
}

export const auditApi = {
  async list(params: AuditListParams) {
    const { data } = await client.get('/audit', { params });
    return data as { items: AuditEntry[]; total: number };
  },
  async activity(params: ActivityParams = {}) {
    const { data } = await client.get('/audit/activity', { params });
    return data as { items: AuditActivityRow[] };
  },
  async verify() {
    const { data } = await client.get('/audit/verify');
    return data as { ok: boolean; failed_id: number | null; entries: number };
  },
};
