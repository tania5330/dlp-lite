import { client } from './client';

export type ReportKind = 'pdf' | 'word' | 'excel';

export interface ReportItem {
  id: string;
  kind: string;
  status: string;
  url: string | null;
  error?: string | null;
  created_at?: string | null;
}

export const reportsApi = {
  async create(kind: ReportKind, filters: Record<string, unknown> = {}) {
    const { data } = await client.post('/reports', { kind, filters });
    return data as ReportItem;
  },
  async status(id: string) {
    const { data } = await client.get(`/reports/${id}`);
    return data as ReportItem;
  },
  async list() {
    const { data } = await client.get('/reports');
    return data as { items: ReportItem[] };
  },
  async download(id: string): Promise<Blob> {
    const { data } = await client.get(`/reports/${id}/download`, { responseType: 'blob' });
    return data as Blob;
  },
};
