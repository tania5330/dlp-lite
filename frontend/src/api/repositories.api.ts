import { client } from './client';

export interface RepositoryConfig {
  id?: number;
  repository_id?: number;
  cron_expression: string;
  window_start_hour: number;
  window_end_hour: number;
  rate_limit_files_per_min: number;
  max_file_size_mb: number;
  ocr_dpi: number;
  ocr_max_pages: number;
  semantic_threshold: number;
  auto_quarantine: boolean;
  exclude_globs: string[];
  include_extensions: string[];
  custom_regex: Record<string, unknown>[];
  is_active: boolean;
}

export interface Repository {
  id: number;
  name: string;
  type: string;
  base_path: string;
  is_active: boolean;
  created_at: string;
  config?: RepositoryConfig | null;
}

export interface ScanRun {
  id: number;
  repository_id: number;
  started_at: string;
  finished_at: string | null;
  files_processed: number;
  status: string;
}

export interface RepositoryCreate {
  name: string;
  type: string;
  base_path: string;
  is_active?: boolean;
  config?: Partial<RepositoryConfig>;
}

export const repositoriesApi = {
  async list() {
    const { data } = await client.get('/repositories');
    return data as Repository[];
  },
  async create(payload: RepositoryCreate) {
    const { data } = await client.post('/repositories', payload);
    return data as Repository;
  },
  async update(id: number, payload: { name?: string; base_path?: string; is_active?: boolean }) {
    const { data } = await client.patch(`/repositories/${id}`, payload);
    return data as Repository;
  },
  async updateConfig(id: number, config: Partial<RepositoryConfig>) {
    const { data } = await client.put(`/repositories/${id}/config`, config);
    return data;
  },
  async scan(id: number, sync = true) {
    const { data } = await client.post(`/repositories/${id}/scan`, null, { params: { sync } });
    return data;
  },
  async runs(id: number) {
    const { data } = await client.get(`/repositories/${id}/runs`);
    return data as ScanRun[];
  },
};
