"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { logout } from "@/app/login/actions";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/vacatures", label: "Vacatures" },
  { href: "/functies", label: "Functies" },
  { href: "/concurrenten", label: "Concurrenten" },
  { href: "/salarisbenchmark", label: "Salarisbenchmark" },
  { href: "/arbeidsvoorwaarden", label: "Arbeidsvoorwaarden" },
  { href: "/trends", label: "Trends" },
  { href: "/controle", label: "Controle" },
];

export function Sidebar({ userEmail }: { userEmail: string | null }) {
  const pathname = usePathname();

  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-(--border-hairline) bg-(--surface-1)">
      <div className="flex flex-col gap-3 px-5 py-5">
        <div className="w-fit rounded-md bg-white p-2">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/smt-logo.svg" alt="SMT" width={86} height={37} />
        </div>
        <div>
          <p className="font-heading text-sm font-bold uppercase tracking-wide text-(--text-primary)">
            Recruitment Intelligence
          </p>
          <p className="text-xs text-(--text-muted)">Platform</p>
        </div>
      </div>
      <nav className="flex flex-1 flex-col gap-0.5 px-3">
        {NAV_ITEMS.map((item) => {
          const active =
            pathname === item.href || pathname.startsWith(item.href + "/");
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                active
                  ? "bg-(--brand-primary) text-white"
                  : "text-(--text-secondary) hover:bg-(--background)"
              }`}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="border-t border-(--border-hairline) px-5 py-4">
        {userEmail && (
          <p className="mb-2 truncate text-xs text-(--text-muted)" title={userEmail}>
            {userEmail}
          </p>
        )}
        <form action={logout}>
          <button
            type="submit"
            className="text-sm font-medium text-(--text-secondary) hover:text-(--text-primary)"
          >
            Uitloggen
          </button>
        </form>
      </div>
    </aside>
  );
}
