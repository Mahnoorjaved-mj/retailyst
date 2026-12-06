import type { AppKey } from "@shared/lib/apps";

export type Role = "super_admin" | "store_admin" | "staff";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  store_id: string | null;
  is_active: boolean;
}

export interface Permissions {
  can_upload: boolean;
  can_use_whatsapp: boolean;
  can_approve: boolean;
}

/** The logged-in user, from GET /auth/me. */
export interface Me extends User {
  store_name: string | null;
  /** App keys this user can open (already filtered by store switches and user access). */
  apps: string[];
  permissions: Permissions;
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface MessageResponse {
  message: string;
}

// ---------- Stores ----------

export type DateFormat = "DD/MM/YYYY" | "MM/DD/YYYY" | "YYYY-MM-DD" | "DD-MM-YYYY" | "DD.MM.YYYY";
export type TaxMode = "inclusive" | "exclusive";
export type WeekStart =
  "monday" | "tuesday" | "wednesday" | "thursday" | "friday" | "saturday" | "sunday";
export type StoreStatus = "active" | "suspended";

/** The settings a store can change. */
export interface StoreSettings {
  name: string;
  country: string;
  currency: string;
  timezone: string;
  date_format: DateFormat;
  tax_mode: TaxMode;
  week_start: WeekStart;
}

export interface Store extends StoreSettings {
  id: string;
  status: StoreStatus;
  suspended_at: string | null;
  created_at: string;
}

export interface StoreDetail extends Store {
  branch_count: number;
  user_count: number;
}

export type UserStatus = "active" | "invited" | "inactive";

export interface StoreUser extends User {
  status: UserStatus;
  created_at: string;
}

export interface FeatureSwitch {
  key: string;
  label: string;
  enabled: boolean;
  default: boolean;
}

export interface AppSwitch extends FeatureSwitch {
  key: AppKey;
  features: FeatureSwitch[];
}

export interface AuditLogEntry {
  id: string;
  store_id: string | null;
  user_id: string | null;
  user_email: string | null;
  action: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditLogFilters {
  store_id?: string;
  date_from?: string;
  date_to?: string;
  action?: string;
  limit?: number;
  offset?: number;
}

// ---------- Store Admin ----------

export interface Branch {
  id: string;
  code: string;
  name: string;
}

export interface UserAccess {
  user_id: string;
  role: Role;
  apps: string[];
  branch_ids: string[];
  can_upload: boolean;
  can_use_whatsapp: boolean;
  can_approve: boolean;
  note: string | null;
}

export type UserAccessInput = Omit<UserAccess, "user_id" | "role" | "note">;

// ---------- POS webhook ----------

export interface WebhookKey {
  id: string;
  key_id: string;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
}

export interface WebhookKeyCreated extends WebhookKey {
  /** Shown only once, right after the key is made. */
  secret: string;
  endpoint: string;
}

export type WebhookEventStatus = "queued" | "processing" | "done" | "rejected" | "failed" | "test";

export interface WebhookEvent {
  id: string;
  received_at: string;
  bills_count: number;
  is_test: boolean;
  status: WebhookEventStatus;
  attempts: number;
  accepted: number;
  duplicates: number;
  rejected: { branch_code: string; bill_no: string; reasons: string[] }[];
  error: string | null;
  processed_at: string | null;
}

export interface WebhookStatus {
  enabled: boolean;
  key: WebhookKey | null;
  endpoint: string;
  connected: boolean;
  last_sale_at: string | null;
  events_today: number;
  problems: WebhookEvent[];
}

export interface WebhookTestResult {
  test: boolean;
  accepted: number;
  rejected: { bill_no: string; reasons: string[] }[];
}

// ---------- Data Hub ----------

export type DataKind = "sales" | "products" | "stock";
export type UploadStatus = "pending" | "processing" | "done" | "failed";

export interface MappingField {
  name: string;
  label: string;
  required: boolean;
}

/** field name -> column name in the file */
export type ColumnMapping = Record<string, string>;

export interface UploadPreview {
  kind: DataKind;
  file_name: string;
  columns: string[];
  sample_rows: Record<string, string>[];
  fields: MappingField[];
  one_of: string[];
  guessed_mapping: ColumnMapping;
  saved_mapping: ColumnMapping | null;
  problems: string[];
}

export interface Upload {
  id: string;
  kind: DataKind;
  file_name: string;
  status: UploadStatus;
  rows_total: number;
  rows_ok: number;
  rows_bad: number;
  rows_skipped: number;
  message: string | null;
  uploaded_by: string | null;
  created_at: string;
  finished_at: string | null;
  /** Failed and the file is still kept, so it can be processed again. */
  can_retry: boolean;
}

export interface Readiness {
  app: string;
  label: string;
  enabled: boolean;
  ready: boolean;
  missing: string[];
}

export interface DataLimits {
  max_file_mb: number;
  max_rows: number;
}

export type MatchStatus = "new" | "merged" | "rejected";

export interface MatchProduct {
  id: string;
  sku: string | null;
  name: string | null;
  category: string | null;
}

export interface ProductMatch {
  id: string;
  score: number;
  status: MatchStatus;
  product_a: MatchProduct;
  product_b: MatchProduct;
  created_at: string;
}
