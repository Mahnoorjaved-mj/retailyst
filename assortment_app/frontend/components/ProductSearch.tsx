import { useState } from "react";

import { Input, errorText, useDebouncedValue } from "@shared/index";

import { useProductSearch } from "../api";
import { useFeatureGuard } from "../context";
import type { Product } from "../types";

interface ProductSearchProps {
  label: string;
  selected: Product | null;
  onSelect: (product: Product | null) => void;
  placeholder?: string;
}

/** Type part of a name or SKU, then pick a product from the list. */
export function ProductSearch({ label, selected, onSelect, placeholder }: ProductSearchProps) {
  const [text, setText] = useState("");
  const debounced = useDebouncedValue(text, 300);
  const results = useProductSearch(debounced);
  // Product search belongs to the Recommendations feature.
  const forbidden = useFeatureGuard("recommendations", results.error);
  const open = text.trim().length >= 2 && debounced.trim().length >= 2;

  if (selected) {
    return (
      <div>
        <p className="mb-1 block text-sm font-medium text-slate-700">{label}</p>
        <div className="flex items-center justify-between gap-2 rounded-md border border-brand-500 bg-brand-50 px-3 py-2 text-sm text-slate-900">
          <span className="truncate">
            {selected.name}
            {selected.sku && <span className="ml-1 text-slate-500">({selected.sku})</span>}
          </span>
          <button
            type="button"
            onClick={() => onSelect(null)}
            aria-label={`Clear ${label.toLowerCase()}`}
            className="rounded px-1.5 text-lg leading-none text-slate-500 hover:bg-white hover:text-slate-800"
          >
            <span aria-hidden>&times;</span>
          </button>
        </div>
      </div>
    );
  }

  let list = null;
  if (open) {
    if (forbidden) {
      list = (
        <p className="px-3 py-2 text-slate-500">Product search is turned off for your store.</p>
      );
    } else if (results.isError) {
      list = <p className="px-3 py-2 text-red-700">{errorText(results.error)}</p>;
    } else if (!results.data) {
      list = <p className="px-3 py-2 text-slate-500">Searching...</p>;
    } else if (results.data.length === 0) {
      list = <p className="px-3 py-2 text-slate-500">No products found.</p>;
    } else {
      list = (
        <ul aria-label={`${label} results`}>
          {results.data.map((product) => (
            <li key={product.id}>
              <button
                type="button"
                className="block w-full px-3 py-2 text-left hover:bg-slate-50 focus:bg-slate-50 focus:outline-none"
                onClick={() => {
                  onSelect(product);
                  setText("");
                }}
              >
                <span className="text-slate-900">{product.name}</span>
                <span className="block text-xs text-slate-500">
                  {[product.sku, product.category].filter(Boolean).join(" · ") || "No category"}
                </span>
              </button>
            </li>
          ))}
        </ul>
      );
    }
  }

  return (
    <div className="relative">
      <Input
        label={label}
        type="search"
        autoComplete="off"
        value={text}
        placeholder={placeholder ?? "Type 2 or more letters"}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Escape") setText("");
        }}
      />
      {list && (
        <div className="absolute z-20 mt-1 max-h-72 w-full overflow-y-auto rounded-md border border-slate-200 bg-white text-sm shadow-lg">
          {list}
        </div>
      )}
    </div>
  );
}
