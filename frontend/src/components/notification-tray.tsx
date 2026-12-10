"use client";

import { useState } from "react";

import type { AlertEvent } from "@/types";
import { SeverityBadge } from "./severity-badge";

export function NotificationTray({ events }: { events: AlertEvent[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="relative rounded-md border border-slate-700 px-3 py-1.5 text-sm hover:bg-slate-800"
        aria-label="Notifications"
      >
        🔔
        {events.length > 0 ? (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
            {events.length}
          </span>
        ) : null}
      </button>
      {open ? (
        <div className="absolute right-0 z-50 mt-2 w-80 rounded-lg border border-slate-700 bg-slate-900 p-2 shadow-xl">
          <p className="px-2 py-1 text-xs uppercase tracking-wide text-slate-400">Live alerts</p>
          {events.length === 0 ? (
            <p className="px-2 py-3 text-sm text-slate-500">No live alerts yet.</p>
          ) : (
            <ul className="max-h-80 overflow-auto">
              {events.map((event, index) => (
                <li
                  key={event.alert_id ?? `${event.value}-${index}`}
                  className="rounded-md px-2 py-2 text-sm hover:bg-slate-800"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate">{event.title ?? event.value}</span>
                    {event.severity ? <SeverityBadge value={event.severity} /> : null}
                  </div>
                  <p className="mt-1 truncate text-xs text-slate-400">
                    {event.value}
                    {typeof event.score === "number" ? ` · score ${event.score}` : ""}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
    </div>
  );
}
