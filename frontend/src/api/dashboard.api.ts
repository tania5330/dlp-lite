import { client } from './client';

export interface TrendPoint {
  date: string;
  count: number;
}

export interface KPISummary {
  total_files: number;
  quarantined_files: number;
  total_findings: number;
  open_findings: number;
  quarantined_findings: number;
  dismissed_findings: number;
  by_severity: Record<string, number>;
  by_type: Record<string, number>;
  by_category: Record<string, number>;
  by_status: Record<string, number>;
  by_location: Record<string, number>;
  mttr_hours: number | null;
  trends: TrendPoint[];
}

export const dashboardApi = {
  async summary(): Promise<KPISummary> {
    const { data } = await client.get('/dashboard/summary');
    return data;
  },
};
