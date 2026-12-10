"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";

import { apiFetch, getAccessToken, logout } from "@/lib/api";
import { connectAlerts } from "@/lib/ws";
import type { AlertEvent, User } from "@/types";
import { NotificationTray } from "./notification-tray";

const NAV = [
  { href: "/executive", label: "Executive" },
  { href: "/soc", label: "SOC" },
  { href: "/incidents", label: "Incidents" },
  { href: "/hunting", label: "Hunting" },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const [events, setEvents] = useState<AlertEvent[]>([]);
  const [email, setEmail] = useState("");
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    if (!getAccessToken()) {
      router.replace("/login");
      return;
    }
    setChecked(true);
    apiFetch<User>("/auth/me")
      .then((user) => setEmail(user.email))
      .catch(() => undefined);
  }, [router]);

  useEffect(() => {
    if (!checked) return;
    return connectAlerts((event) => {
      if (event.event !== "alert.created") return;
      setEvents((previous) => [event, ...previous].slice(0, 20));
      void queryClient.invalidateQueries({ queryKey: ["alerts"] });
      void queryClient.invalidateQueries({ queryKey: ["indicators"] });
    });
  }, [checked, queryClient]);

  if (!checked) {
    return <div className="p-8 text-slate-400">Loading…</div>;
  }

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-40 border-b border-slate-800 bg-slate-950/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-4 py-3">
          <Link href="/executive" className="flex items-center gap-2 font-semibold text-sky-400">
            ◈ ThreatLens
          </Link>
          <nav className="flex flex-1 gap-1 overflow-x-auto">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-md px-3 py-1.5 text-sm transition-colors ${
                  pathname.startsWith(item.href)
                    ? "bg-sky-500/15 text-sky-300"
                    : "text-slate-400 hover:bg-slate-800 hover:text-slate-200"
                }`}
              >
                {item.label}
              </Link>
            ))}
          </nav>
          <NotificationTray events={events} />
          <span className="hidden text-xs text-slate-400 md:inline">{email}</span>
          <button
            type="button"
            onClick={() => {
              logout();
              router.push("/login");
            }}
            className="rounded-md border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
          >
            Sign out
          </button>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">{children}</main>
    </div>
  );
}
