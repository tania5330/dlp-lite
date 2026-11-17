import { client } from './client';

export interface RemediationAction {
  id: number;
  finding_id: number;
  action_type: string;
  details: string | null;
  actor_username: string | null;
  created_at: string | null;
  data_type: string | null;
  severity: string | null;
  file_path: string | null;
}

export interface QuarantinedFile {
  file_id: number;
  path: string;
  hash: string;
  size: number;
  scan_status: string;
  findings: number;
}

export const remediationApi = {
  async list(params: { page?: number; size?: number; action_type?: string } = {}) {
    const { data } = await client.get('/remediation', { params });
    return data as { items: RemediationAction[]; total: number; page: number; size: number };
  },
  async quarantine() {
    const { data } = await client.get('/remediation/quarantine');
    return data as { items: QuarantinedFile[] };
  },
  async quarantineFinding(id: number) {
    const { data } = await client.post(`/findings/${id}/quarantine`);
    return data;
  },
  async restoreFinding(id: number) {
    const { data } = await client.post(`/findings/${id}/restore`);
    return data;
  },
  async tagFinding(id: number, tags: string[]) {
    const { data } = await client.post(`/findings/${id}/tag`, { tags });
    return data;
  },
};
