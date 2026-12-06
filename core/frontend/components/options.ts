import type { SelectOption } from "@shared/index";

import type { DateFormat, StoreSettings, TaxMode, WeekStart } from "../types";

export const DATE_FORMATS: DateFormat[] = [
  "DD/MM/YYYY",
  "MM/DD/YYYY",
  "YYYY-MM-DD",
  "DD-MM-YYYY",
  "DD.MM.YYYY",
];

export const TAX_MODES: { value: TaxMode; label: string }[] = [
  { value: "inclusive", label: "Prices include tax" },
  { value: "exclusive", label: "Prices do not include tax" },
];

export const WEEK_DAYS: WeekStart[] = [
  "monday",
  "tuesday",
  "wednesday",
  "thursday",
  "friday",
  "saturday",
  "sunday",
];

export const WEEK_DAY_OPTIONS: SelectOption[] = WEEK_DAYS.map((day) => ({
  value: day,
  label: day[0].toUpperCase() + day.slice(1),
}));

export const DEFAULT_STORE_SETTINGS: StoreSettings = {
  name: "",
  country: "PK",
  currency: "PKR",
  timezone: "Asia/Karachi",
  date_format: "DD/MM/YYYY",
  tax_mode: "inclusive",
  week_start: "monday",
};

export const ROLE_LABELS = {
  super_admin: "Super Admin",
  store_admin: "Store Admin",
  staff: "Staff",
} as const;

/** Pick only the settings fields from a store. */
export function storeSettingsOf(store: StoreSettings): StoreSettings {
  const { name, country, currency, timezone, date_format, tax_mode, week_start } = store;
  return { name, country, currency, timezone, date_format, tax_mode, week_start };
}
