import type { ReactNode } from "react";

interface PageHeaderProps {
  title: string;
  /** A short grey line right under the title, for example an app's tagline. */
  tagline?: string;
  description?: string;
  actions?: ReactNode;
}

export function PageHeader({ title, tagline, description, actions }: PageHeaderProps) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
        {tagline && <p className="text-sm text-slate-500">{tagline}</p>}
        {description && <p className="mt-1 text-sm text-slate-600">{description}</p>}
      </div>
      {actions && <div className="flex gap-2">{actions}</div>}
    </div>
  );
}
