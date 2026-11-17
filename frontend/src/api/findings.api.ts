import { client } from './client';

export interface Finding {
  id: number;
  file_id: number;
  data_type: string;
  category: string;
  severity: string;
  confidence: number;
  snippet: string | null;
  source: string | null;
  status: string;
  detected_at: string | null;
  file_path: string | null;
}

export interface FindingListParams {
  page?: number;
  size?: number;
  severity?: string;
  status?: string;
  category?: string;
  data_type?: string;
  q?: string;
}

export interface FindingListResponse {
  items: Finding[];
  total: number;
  page: number;
  size: number;
  facets?: { by_severity?: Record<string, number> };
}

export const findingsApi = {
  async list(params: FindingListParams = {}): Promise<FindingListResponse> {
    const { data } = await client.get('/findings', { params });
    return data;
  },
  async dismiss(id: number, reason: string) {
    const { data } = await client.post(`/findings/${id}/dismiss`, { reason });
    return data;
  },
  async bulkDismiss(ids: number[], reason: string) {
    const { data } = await client.post('/findings/bulk-dismiss', { ids, reason });
    return data;
  },
  async quarantine(id: number) {
    const { data } = await client.post(`/findings/${id}/quarantine`);
    return data;
  },
  async restore(id: number) {
    const { data } = await client.post(`/findings/${id}/restore`);
    return data;
  },
  async tag(id: number, tags: string[]) {
    const { data } = await client.post(`/findings/${id}/tag`, { tags });
    return data;
  },
};
