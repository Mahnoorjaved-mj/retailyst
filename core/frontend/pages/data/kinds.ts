import type { ColumnMapping, DataKind, UploadPreview } from "../../types";

export const KINDS: { value: DataKind; label: string; help: string }[] = [
  {
    value: "sales",
    label: "Sales",
    help: "Each row is one item on a bill: branch, bill number, date, product, quantity and price.",
  },
  {
    value: "products",
    label: "Products",
    help: "Your product list: SKU, name, category, unit and cost price.",
  },
  {
    value: "stock",
    label: "Stock",
    help: "How much of each product each branch has on hand.",
  },
];

export const KIND_LABELS: Record<DataKind, string> = {
  sales: "Sales",
  products: "Products",
  stock: "Stock",
};

export const ACCEPTED_EXTENSIONS = [".csv", ".xlsx"];

/** Start from the saved mapping when all its columns are in this file, else from the guess. */
export function initialMapping(preview: UploadPreview): {
  mapping: ColumnMapping;
  usedSaved: boolean;
} {
  const saved = preview.saved_mapping;
  const savedColumns = saved ? Object.values(saved).filter(Boolean) : [];
  const usedSaved =
    savedColumns.length > 0 && savedColumns.every((column) => preview.columns.includes(column));
  const source = (usedSaved ? saved : preview.guessed_mapping) ?? {};
  const mapping: ColumnMapping = {};
  for (const field of preview.fields) {
    const column = source[field.name];
    mapping[field.name] = column && preview.columns.includes(column) ? column : "";
  }
  return { mapping, usedSaved };
}

/** Problems with a mapping, checked in the browser before sending. Empty = fine. */
export function mappingErrors(preview: UploadPreview, mapping: ColumnMapping): string[] {
  const errors: string[] = [];
  for (const field of preview.fields) {
    if (field.required && !mapping[field.name]) {
      errors.push(`Choose a column for ${field.label}.`);
    }
  }
  if (preview.one_of.length > 0 && !preview.one_of.some((name) => mapping[name])) {
    const labels = preview.one_of.map(
      (name) => preview.fields.find((f) => f.name === name)?.label ?? name,
    );
    errors.push(`Choose a column for at least one of: ${labels.join(", ")}.`);
  }
  const chosen = Object.values(mapping).filter(Boolean);
  if (chosen.length !== new Set(chosen).size) {
    errors.push("The same column is chosen for two fields.");
  }
  return errors;
}

/** Only the fields that have a column. */
export function cleanMapping(mapping: ColumnMapping): ColumnMapping {
  return Object.fromEntries(Object.entries(mapping).filter(([, column]) => column));
}
