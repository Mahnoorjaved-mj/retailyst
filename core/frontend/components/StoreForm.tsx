import { useState, type FormEvent } from "react";

import { Button, Input, Select } from "@shared/index";

import type { DateFormat, StoreSettings, TaxMode, WeekStart } from "../types";
import { DATE_FORMATS, DEFAULT_STORE_SETTINGS, TAX_MODES, WEEK_DAY_OPTIONS } from "./options";

interface StoreFormProps {
  initial?: StoreSettings;
  onSubmit: (values: StoreSettings) => void;
  /** Give the form an id to submit it from a button outside (for example a Modal footer). */
  id?: string;
  submitLabel?: string;
  submitting?: boolean;
  disabled?: boolean;
}

/** All store settings: name, country, currency, time zone, date format, tax and week start. */
export function StoreForm({
  initial = DEFAULT_STORE_SETTINGS,
  onSubmit,
  id,
  submitLabel,
  submitting = false,
  disabled = false,
}: StoreFormProps) {
  const [values, setValues] = useState<StoreSettings>(initial);

  function set<K extends keyof StoreSettings>(key: K, value: StoreSettings[K]) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit({
      ...values,
      name: values.name.trim(),
      country: values.country.trim().toUpperCase(),
      currency: values.currency.trim().toUpperCase(),
      timezone: values.timezone.trim(),
    });
  }

  return (
    <form id={id} onSubmit={handleSubmit} className="space-y-4">
      <fieldset disabled={disabled} className="grid gap-4 sm:grid-cols-2">
        <Input
          label="Store name"
          required
          className="sm:col-span-2"
          value={values.name}
          onChange={(e) => set("name", e.target.value)}
        />
        <Input
          label="Country"
          hint="Two letters, for example PK."
          required
          minLength={2}
          maxLength={2}
          value={values.country}
          onChange={(e) => set("country", e.target.value.toUpperCase())}
        />
        <Input
          label="Currency"
          hint="Three letters, for example PKR."
          required
          minLength={3}
          maxLength={3}
          value={values.currency}
          onChange={(e) => set("currency", e.target.value.toUpperCase())}
        />
        <Input
          label="Time zone"
          hint="For example Asia/Karachi."
          required
          value={values.timezone}
          onChange={(e) => set("timezone", e.target.value)}
        />
        <Select
          label="Date format"
          options={DATE_FORMATS.map((f) => ({ value: f, label: f }))}
          value={values.date_format}
          onChange={(e) => set("date_format", e.target.value as DateFormat)}
        />
        <Select
          label="Tax"
          options={TAX_MODES}
          value={values.tax_mode}
          onChange={(e) => set("tax_mode", e.target.value as TaxMode)}
        />
        <Select
          label="Week starts on"
          options={WEEK_DAY_OPTIONS}
          value={values.week_start}
          onChange={(e) => set("week_start", e.target.value as WeekStart)}
        />
      </fieldset>
      {submitLabel && (
        <Button type="submit" loading={submitting} disabled={disabled}>
          {submitLabel}
        </Button>
      )}
    </form>
  );
}
