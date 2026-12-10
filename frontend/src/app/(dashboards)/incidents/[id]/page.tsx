"use client";

import { useQueryClient } from "@tanstack/react-query";
import { use, useState } from "react";

import { SeverityBadge } from "@/components/severity-badge";
import { Panel } from "@/components/widget-grid";
import { useIncident } from "@/hooks/useIncidents";
import { apiFetch, downloadFile } from "@/lib/api";
import type { Report } from "@/types";

export default function IncidentDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const queryClient = useQueryClient();
  const { data: incident, isLoading } = useIncident(id);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  const addNote = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!note.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/incidents/${id}/timeline`, {
        method: "POST",
        body: JSON.stringify({ content: note, entry_type: "note" }),
      });
      setNote("");
      await queryClient.invalidateQueries({ queryKey: ["incident", id] });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add note");
    } finally {
      setBusy(false);
    }
  };

  const generateReport = async () => {
    setBusy(true);
    setError(null);
    try {
      setReport(
        await apiFetch<Report>(`/incidents/${id}/report`, { method: "POST" }),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report");
    } finally {
      setBusy(false);
    }
  };

  const download = async () => {
    if (!report) return;
    const blob = await downloadFile(`/reports/${report.id}/download`);
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${report.name}.pdf`;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  if (isLoading) return <p className="text-slate-400">Loading incident…</p>;
  if (!incident) return <p className="text-slate-400">Incident not found.</p>;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-semibold">{incident.title}</h1>
        <SeverityBadge value={incident.severity} />
        <SeverityBadge value={incident.status} />
      </div>
      <p className="text-sm text-slate-400">{incident.description ?? "No description."}</p>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Panel title="Timeline (append-only)" className="xl:col-span-2">
          <ol className="space-y-3">
            {incident.timeline.map((entry) => (
              <li key={entry.id} className="flex gap-3">
                <span className="mt-1 h-2 w-2 flex-none rounded-full bg-sky-400" />
                <div>
                  <p className="text-sm">{entry.content}</p>
                  <p className="text-xs text-slate-500">
                    {entry.entry_type} · {new Date(entry.created_at).toLocaleString()}
                  </p>
                </div>
              </li>
            ))}
            {incident.timeline.length === 0 ? (
              <li className="text-sm text-slate-500">No timeline entries yet.</li>
            ) : null}
          </ol>
          <form onSubmit={addNote} className="mt-4 flex gap-2">
            <input
              className="input"
              placeholder="Add an investigation note…"
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
            <button type="submit" className="btn" disabled={busy || !note.trim()}>
              Add
            </button>
          </form>
        </Panel>

        <Panel title="Workspace">
          <dl className="space-y-2 text-sm text-slate-300">
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Incident ID</dt>
              <dd className="font-mono text-xs">{incident.id}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Created</dt>
              <dd className="text-xs">{new Date(incident.created_at).toLocaleString()}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Updated</dt>
              <dd className="text-xs">{new Date(incident.updated_at).toLocaleString()}</dd>
            </div>
            <div className="flex justify-between gap-2">
              <dt className="text-slate-500">Entries</dt>
              <dd>{incident.timeline.length}</dd>
            </div>
          </dl>
          <div className="mt-4 space-y-2">
            <button type="button" className="btn w-full" onClick={generateReport} disabled={busy}>
              Generate PDF report
            </button>
            {report ? (
              <button type="button" className="btn-ghost w-full" onClick={download}>
                Download “{report.name}”
              </button>
            ) : null}
            {error ? <p className="text-xs text-red-400">{error}</p> : null}
          </div>
        </Panel>
      </div>
    </div>
  );
}
