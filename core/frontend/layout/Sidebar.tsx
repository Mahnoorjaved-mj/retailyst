import { NavLink } from "react-router";

import { APPS } from "../apps";
import type { Me } from "../types";

interface NavItem {
  to: string;
  label: string;
  /** Small grey line under the label (an app's tagline). */
  hint?: string;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

/** The sidebar sections this user can see. */
function navSections(me: Me): NavSection[] {
  const sections: NavSection[] = [];
  const apps = APPS.filter((app) => me.apps.includes(app.key));
  if (apps.length > 0) {
    sections.push({
      title: "Apps",
      items: apps.map((app) => ({ to: app.path, label: app.name, hint: app.tagline })),
    });
  }
  if (me.store_id && me.role !== "super_admin") {
    const data: NavItem[] = [];
    if (me.permissions.can_upload) data.push({ to: "/data/upload", label: "Upload data" });
    data.push(
      { to: "/data/uploads", label: "Upload history" },
      { to: "/data/readiness", label: "Data readiness" },
      { to: "/data/matches", label: "Product matching" },
    );
    sections.push({ title: "Data", items: data });
  }
  if (me.role === "store_admin") {
    sections.push({
      title: "Settings",
      items: [
        { to: "/settings/store", label: "Store" },
        { to: "/settings/branches", label: "Branches" },
        { to: "/settings/users", label: "Users" },
        { to: "/settings/webhook", label: "POS webhook" },
      ],
    });
  }
  if (me.role === "super_admin") {
    sections.push({
      title: "Admin",
      items: [
        { to: "/admin/stores", label: "Stores" },
        { to: "/admin/audit-log", label: "Audit log" },
      ],
    });
  }
  return sections;
}

function navClass({ isActive }: { isActive: boolean }) {
  return `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition ${
    isActive
      ? "bg-brand-50 text-brand-700"
      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
  }`;
}

function NavBadge({ letter }: { letter: string }) {
  return (
    <span
      aria-hidden
      className="flex h-6 w-6 items-center justify-center rounded bg-slate-200 text-xs font-semibold text-slate-700"
    >
      {letter}
    </span>
  );
}

export function Sidebar({ me }: { me: Me }) {
  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-slate-200 bg-white">
      <NavLink to="/" className="px-5 py-5 text-xl font-bold text-brand-700">
        Retailyst
      </NavLink>
      <nav aria-label="Main" className="flex flex-1 flex-col gap-1 px-3 pb-6">
        {navSections(me).map((section) => (
          <div key={section.title} className="flex flex-col gap-1">
            <p className="px-3 pt-4 pb-1 text-xs font-semibold tracking-wide text-slate-400 uppercase first:pt-2">
              {section.title}
            </p>
            {section.items.map((item) => (
              <NavLink key={item.to} to={item.to} className={navClass}>
                <NavBadge letter={item.label[0]} />
                {item.hint ? (
                  <span className="min-w-0">
                    <span className="block">{item.label}</span>
                    <span className="block text-xs font-normal text-slate-500">{item.hint}</span>
                  </span>
                ) : (
                  item.label
                )}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
    </aside>
  );
}
