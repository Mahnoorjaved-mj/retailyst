export type Role = "super_admin" | "store_admin" | "staff";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  store_id: string | null;
  is_active: boolean;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}
