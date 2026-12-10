"use client";

import Link from "next/link";

import { SeverityBadge } from "@/components/severity-badge";
import { Panel } from "@/components/widget-grid";
import { useIncidents } from "@/hooks/useIncidents";

export default function IncidentsPage() {
  const { data, isLoading } = useIncidents();
  const incidents = data?.items ?? [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">Incidents</h1>
        <p className="text-sm text-slate-400">
          Investigation workspaces with append-only timelines and PDF reporting.
        </p>
      </div>
      <Panel title="Open incidents">
        {isLoading ? (
          <p className="text-sm text-slate-400">Loading incidents…</p>
        ) : incidents.length === 0 ? (
          <p className="text-sm text-slate-500">
            No incidents yet. Run the seed script or create one via the API.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="th">Title</th>
                  <th className="th">Severity</th>
                  <th className="th">Status</th>
                  <th className="th">Created</th>
                </tr>
              </thead>
              <tbody>
                {incidents.map((incident) => (
                  <tr key={incident.id} className="hover:bg-slate-800/60">
                    <td className="td">
                      <Link className="text-sky-400 hover:underline" href={`/incidents/${incident.id}`}>
                        {incident.title}
                      </Link>
                    </td>
                    <td className="td"><SeverityBadge value={incident.severity} /></td>
                    <td className="td"><SeverityBadge value={incident.status} /></td>
                    <td className="td text-xs text-slate-400">
                      {new Date(incident.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
