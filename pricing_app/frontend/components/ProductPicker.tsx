import { useState } from "react";

import { Input, errorText, useDebouncedValue } from "@shared/index";

import { useProductSearch } from "../api";
import type { ProductOption } from "../types";

/** Type part of a name or SKU, then pick a product from the list. */
export function ProductPicker({
  label,
  onSelect,
  placeholder = "Type at least 2 letters",
}: {
  label: string;
  onSelect: (product: ProductOption) => void;
  placeholder?: string;
}) {
  const [text, setText] = useState("");
  const debounced = useDebouncedValue(text, 300);
  const results = useProductSearch(debounced);
  const open = text.trim().length >= 2 && debounced.trim().length >= 2;

  let list = null;
  if (open) {
    if (results.isError) {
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
        value={text}
        placeholder={placeholder}
        autoComplete="off"
        onChange={(event) => setText(event.target.value)}
      />
      {list && (
        <div className="absolute z-10 mt-1 max-h-72 w-full overflow-y-auto rounded-md border border-slate-200 bg-white text-sm shadow-lg">
          {list}
        </div>
      )}
    </div>
  );
}
