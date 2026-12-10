"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { SeverityBadge } from "@/components/severity-badge";
import { Panel, StatCard, WidgetGrid } from "@/components/widget-grid";
import { useAlerts } from "@/hooks/useAlerts";
import { useIndicators } from "@/hooks/useIndicators";
import { apiFetch } from "@/lib/api";
import type { Alert } from "@/types";

const SEVERITIES = ["", "critical", "high", "medium", "low"];
const STATUSES = ["", "open", "acknowledged", "resolved"];

export default function SocDashboard() {
  const [status, setStatus] = useState("open");
  const [severity, setSeverity] = useState("");
  const [selected, setSelected] = useState<Alert | null>(null);
  const [busy, setBusy] = useState(false);
  const queryClient = useQueryClient();

  const alerts = useAlerts(status || undefined, severity || undefined);
  const indicators = useIndicators({ page_size: 200 });
  const indicatorMap = useMemo(
    () => new Map((indicators.data?.items ?? []).map((indicator) => [indicator.id, indicator])),
    [indicators.data],
  );

  const items = alerts.data?.items ?? [];
  const counts = useMemo(() => {
    const alertItems = alerts.data?.items ?? [];
    return {
      queue: alerts.data?.total ?? 0,
      critical: alertItems.filter((alert) => alert.severity === "critical").length,
      avg: alertItems.length
        ? alertItems.reduce((sum, alert) => sum + alert.score, 0) / alertItems.length
        : 0,
    };
  }, [alerts.data]);

  const updateAlert = async (id: string, nextStatus: string) => {
    setBusy(true);
    try {
      await apiFetch(`/alerts/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      await queryClient.invalidateQueries({ queryKey: ["alerts"] });
      setSelected((previous) =>
        previous && previous.id === id ? { ...previous, status: nextStatus } : previous,
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">SOC analyst queue</h1>
          <p className="text-sm text-slate-400">
            Alerts sorted newest first, with live WebSocket updates.
          </p>
        </div>
        <div className="flex gap-2">
          <select className="input w-36" value={severity} onChange={(event) => setSeverity(event.target.value)}>
            {SEVERITIES.map((value) => (
              <option key={value} value={value}>
                {value || "all severities"}
              </option>
            ))}
          </select>
          <select className="input w-36" value={status} onChange={(event) => setStatus(event.target.value)}>
            {STATUSES.map((value) => (
              <option key={value} value={value}>
                {value || "all statuses"}
              </option>
            ))}
          </select>
        </div>
      </div>

      <WidgetGrid>
        <StatCard label="Queue" value={counts.queue} hint="matching filters" />
        <StatCard label="Critical in view" value={counts.critical} hint="severity = critical" />
        <StatCard label="Avg alert score" value={counts.avg.toFixed(1)} hint="0–100" />
        <StatCard label="Indicators loaded" value={indicators.data?.total ?? 0} hint="for context" />
      </WidgetGrid>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Panel title="Alert queue" className="xl:col-span-2">
          {alerts.isLoading ? (
            <p className="text-sm text-slate-400">Loading alerts…</p>
          ) : items.length === 0 ? (
            <p className="text-sm text-slate-500">No alerts match the current filters.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="th">Severity</th>
                    <th className="th">Alert</th>
                    <th className="th">Indicator</th>
                    <th className="th">Score</th>
                    <th className="th">Created</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((alert) => (
                    <tr
                      key={alert.id}
                      onClick={() => setSelected(alert)}
                      className={`cursor-pointer hover:bg-slate-800/60 ${
                        selected?.id === alert.id ? "bg-slate-800/80" : ""
                      }`}
                    >
                      <td className="td"><SeverityBadge value={alert.severity} /></td>
                      <td className="td max-w-64 truncate">{alert.title}</td>
                      <td className="td max-w-52 truncate font-mono text-xs">
                        {indicatorMap.get(alert.indicator_id)?.value ?? alert.indicator_id.slice(0, 8)}
                      </td>
                      <td className="td">{alert.score.toFixed(1)}</td>
                      <td className="td whitespace-nowrap text-xs text-slate-400">
                        {new Date(alert.created_at).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <Panel title="Alert detail">
          {selected ? (
            <div className="space-y-3 text-sm">
              <div className="flex items-center gap-2">
                <SeverityBadge value={selected.severity} />
                <SeverityBadge value={selected.status} />
              </div>
              <p className="font-medium">{selected.title}</p>
              <p className="text-slate-400">{selected.message ?? "No details."}</p>
              <dl className="space-y-1 text-xs text-slate-400">
                <div className="flex justify-between gap-2">
                  <dt>Alert ID</dt>
                  <dd className="font-mono">{selected.id}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Indicator</dt>
                  <dd className="truncate font-mono">
                    {indicatorMap.get(selected.indicator_id)?.value ?? selected.indicator_id}
                  </dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Score</dt>
                  <dd>{selected.score.toFixed(1)}</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>Created</dt>
                  <dd>{new Date(selected.created_at).toLocaleString()}</dd>
                </div>
              </dl>
              <div className="flex gap-2">
                <button
                  type="button"
                  className="btn-ghost flex-1"
                  disabled={busy || selected.status !== "open"}
                  onClick={() => updateAlert(selected.id, "acknowledged")}
                >
                  Acknowledge
                </button>
                <button
                  type="button"
                  className="btn flex-1"
                  disabled={busy || selected.status === "resolved"}
                  onClick={() => updateAlert(selected.id, "resolved")}
                >
                  Resolve
                </button>
              </div>
            </div>
          ) : (
            <p className="text-sm text-slate-500">Select an alert from the queue.</p>
          )}
        </Panel>
      </div>
    </div>
  );
}
