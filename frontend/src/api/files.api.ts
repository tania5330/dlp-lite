import { client } from './client';

export interface FileItem {
  id: number;
  path: string;
  hash: string;
  size: number;
  scan_status: string;
  repository_id: number;
  repository_name: string | null;
  findings: number;
  last_modified: string | null;
  created_at: string | null;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  size: number;
}

export interface FileListParams {
  page?: number;
  size?: number;
  scan_status?: string;
  repository_id?: number;
  q?: string;
}

export const filesApi = {
  async list(params: FileListParams): Promise<Paginated<FileItem>> {
    const { data } = await client.get('/files', { params });
    return data;
  },
};
