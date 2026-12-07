"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";

import { cx, Loading } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { ThemeSwatches, useThemeChoice } from "@/lib/theme";

type Item = { href: string; label: string; perm?: string; module?: string; roles?: string[] };

const NAV: Item[] = [
  { href: "/dashboard/", label: "Dashboard", perm: "dashboard:view" },
  { href: "/members/", label: "Members", perm: "members:view" },
  { href: "/payments/", label: "Payments & dues", perm: "payments:take" },
  { href: "/plans/", label: "Plans & PT", perm: "plans:manage" },
  { href: "/cards/", label: "ID cards", perm: "members:edit" },
  { href: "/reminders/", label: "Reminders", perm: "reminders:send" },
  { href: "/classes/", label: "Classes", perm: "classes:manage", module: "classes" },
  { href: "/leads/", label: "Enquiries", perm: "leads:manage" },
  { href: "/import/", label: "Import", perm: "members:import" },
  { href: "/staff/", label: "Staff & payroll", perm: "staff:attendance" },
  { href: "/reports/", label: "Reports", perm: "reports:export" },
  { href: "/audit/", label: "Activity log", perm: "audit:view" },
  { href: "/settings/", label: "Settings", perm: "settings:manage" },
  { href: "/admin/", label: "Gyms", roles: ["super_admin"] },
];

export default function AppLayout({ children }: { children: ReactNode }) {
  const { ready, me, gym, can, hasModule, logout } = useAuth();
  const router = useRouter();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const [theme, setTheme] = useThemeChoice();

  useEffect(() => {
    if (!ready) return;
    if (!me) router.replace("/login/");
    else if (me.must_change_password) router.replace("/change-password/");
  }, [ready, me, router]);

  if (!ready || !me || me.must_change_password) return <Loading />;
  const items = NAV.filter(
    (i) => (!i.roles || i.roles.includes(me.role)) && (!i.perm || can(i.perm)) && (!i.module || hasModule(i.module)),
  );

  return (
    <div className="min-h-screen md:flex">
      <aside className={cx("bg-sidebar text-sidebar-ink md:sticky md:top-0 md:block md:h-screen md:w-60 md:shrink-0 md:overflow-y-auto", open ? "block" : "hidden")}>
        <div className="px-5 py-5">
          <div className="text-xl font-black text-brand">LiftLine</div>
          <div className="truncate text-sm opacity-70">{gym?.name ?? "Platform admin"}</div>
        </div>
        <nav className="space-y-0.5 px-2 pb-6">
          {items.map((i) => (
            <Link
              key={i.href}
              href={i.href}
              onClick={() => setOpen(false)}
              className={cx(
                "block rounded-lg px-3 py-2 text-sm font-medium transition",
                path.startsWith(i.href.slice(0, -1)) ? "bg-brand font-semibold text-on-brand" : "hover:bg-white/10 hover:text-white",
              )}>
              {i.label}
            </Link>
          ))}
          <div className="mt-6 px-3">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide opacity-60">Theme</div>
            <ThemeSwatches dense value={theme} onChange={setTheme} />
            {theme ? (
              <button onClick={() => setTheme(null)} className="mt-2 text-xs underline opacity-70 hover:opacity-100">
                Use gym default
              </button>
            ) : null}
          </div>
          <button onClick={logout} className="mt-4 block w-full rounded-lg px-3 py-2 text-left text-sm opacity-70 hover:bg-white/10 hover:opacity-100">
            Log out ({me.name})
          </button>
        </nav>
      </aside>
      <div className="flex-1">
        <header className="flex items-center justify-between bg-surface px-4 py-3 shadow-sm md:hidden">
          <span className="font-black text-brand">LiftLine</span>
          <button onClick={() => setOpen(!open)} className="rounded-md px-3 py-1 ring-1 ring-gray-300">
            Menu
          </button>
        </header>
        <main className="mx-auto max-w-6xl p-4 md:p-8">{children}</main>
      </div>
    </div>
  );
}
