import { client } from './client';

export interface UserItem {
  id: number;
  email: string;
  username: string;
  is_active: boolean;
  organization_id: number | null;
  roles: string[];
}

export interface UserCreate {
  email: string;
  username: string;
  password: string;
  organization_id?: number | null;
  roles: string[];
}

export const usersApi = {
  async list() {
    const { data } = await client.get('/users');
    return data as UserItem[];
  },
  async create(payload: UserCreate) {
    const { data } = await client.post('/users', payload);
    return data as UserItem;
  },
};
