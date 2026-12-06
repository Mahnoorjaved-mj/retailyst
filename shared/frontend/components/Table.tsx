import type { ReactNode } from "react";

interface TableProps {
  headers: ReactNode[];
  /** Table rows (<tr> elements). */
  children?: ReactNode;
  /** When true, one row with the empty message is shown instead of the children. */
  isEmpty?: boolean;
  emptyMessage?: ReactNode;
  caption?: string;
}

/** A simple styled table. Rows are plain <tr>/<td> elements. */
export function Table({
  headers,
  children,
  isEmpty = false,
  emptyMessage = "Nothing to show yet.",
  caption,
}: TableProps) {
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
      <table className="min-w-full divide-y divide-slate-200 text-sm [&_td]:px-4 [&_td]:py-3 [&_td]:align-top">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead className="bg-slate-50">
          <tr>
            {headers.map((header, index) => (
              <th
                key={index}
                scope="col"
                className="px-4 py-2 text-left text-xs font-semibold tracking-wide whitespace-nowrap text-slate-500 uppercase"
              >
                {header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 text-slate-700">
          {isEmpty ? (
            <tr>
              <td colSpan={headers.length} className="text-center text-slate-500">
                {emptyMessage}
              </td>
            </tr>
          ) : (
            children
          )}
        </tbody>
      </table>
    </div>
  );
}
