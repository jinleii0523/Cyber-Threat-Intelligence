"use client";

import { useEffect, useMemo, useState } from "react";

import { SeverityBadge } from "@/components/severity-badge";
import { Panel, StatCard, WidgetGrid } from "@/components/widget-grid";
import { useIndicator, useRelatedIndicators } from "@/hooks/useIndicators";
import { useSearch } from "@/hooks/useSearch";

interface SavedHunt {
  name: string;
  q: string;
  type?: string;
  minScore: number;
  savedAt: string;
}

function RelationshipGraph({
  center,
  related,
}: {
  center: string;
  related: { id: string; value: string }[];
}) {
  const nodes = related.slice(0, 8);
  const width = 420;
  const height = 260;
  const cx = width / 2;
  const cy = height / 2;
  const radius = 95;

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img" aria-label="Relationship graph">
      {nodes.map((node, index) => {
        const angle = (2 * Math.PI * index) / Math.max(nodes.length, 1) - Math.PI / 2;
        const x = cx + radius * Math.cos(angle);
        const y = cy + radius * Math.sin(angle);
        return (
          <g key={node.id}>
            <line x1={cx} y1={cy} x2={x} y2={y} stroke="#334155" strokeWidth={1} />
            <circle cx={x} cy={y} r={16} fill="#0f172a" stroke="#38bdf8" />
            <text x={x} y={y + 3} textAnchor="middle" fontSize={6.5} fill="#94a3b8">
              {node.value.length > 12 ? `${node.value.slice(0, 12)}…` : node.value}
            </text>
          </g>
        );
      })}
      <circle cx={cx} cy={cy} r={28} fill="#082f49" stroke="#38bdf8" strokeWidth={2} />
      <text x={cx} y={cy + 4} textAnchor="middle" fontSize={7.5} fill="#e0f2fe">
        {center.length > 16 ? `${center.slice(0, 16)}…` : center}
      </text>
    </svg>
  );
}

export default function HuntingPage() {
  const [q, setQ] = useState("");
  const [type, setType] = useState<string | undefined>(undefined);
  const [minScore, setMinScore] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [saved, setSaved] = useState<SavedHunt[]>([]);

  const search = useSearch(q, type, minScore || undefined);
  const detail = useIndicator(selected);
  const related = useRelatedIndicators(selected);

  useEffect(() => {
    try {
      setSaved(JSON.parse(window.localStorage.getItem("threatlens.hunts") ?? "[]") as SavedHunt[]);
    } catch {
      setSaved([]);
    }
  }, []);

  const typeFacet = useMemo(
    () => search.data?.facets.find((facet) => facet.name === "types" || facet.name === "type"),
    [search.data],
  );
  const tagFacet = useMemo(
    () => search.data?.facets.find((facet) => facet.name === "tags"),
    [search.data],
  );
  const results = search.data?.items ?? [];

  const saveHunt = () => {
    const hunt: SavedHunt = {
      name: q || `${type ?? "all types"} ≥ ${minScore}`,
      q,
      type,
      minScore,
      savedAt: new Date().toISOString(),
    };
    const next = [hunt, ...saved].slice(0, 20);
    setSaved(next);
    window.localStorage.setItem("threatlens.hunts", JSON.stringify(next));
  };

  const applyHunt = (hunt: SavedHunt) => {
    setQ(hunt.q);
    setType(hunt.type);
    setMinScore(hunt.minScore);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Threat hunting</h1>
          <p className="text-sm text-slate-400">
            Faceted IOC search, ATT&amp;CK overlay and relationship pivoting.
          </p>
        </div>
        <button type="button" className="btn-ghost" onClick={saveHunt}>
          Save as hunt
        </button>
      </div>

      <div className="card flex flex-wrap gap-2">
        <input
          className="input flex-1 min-w-56"
          placeholder="Search indicator value or description…"
          value={q}
          onChange={(event) => setQ(event.target.value)}
        />
        <select
          className="input w-36"
          value={type ?? ""}
          onChange={(event) => setType(event.target.value || undefined)}
        >
          <option value="">all types</option>
          {["ip", "domain", "url", "hash", "email", "cve"].map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
        <label className="flex items-center gap-2 text-sm text-slate-300">
          min score
          <input
            type="number"
            min={0}
            max={100}
            className="input w-24"
            value={minScore}
            onChange={(event) => setMinScore(Number(event.target.value))}
          />
        </label>
      </div>

      <WidgetGrid>
        <StatCard label="Matches" value={search.data?.total ?? 0} hint="current query" />
        <StatCard label="Selected" value={detail.data?.type ?? "–"} hint={detail.data?.value ?? "click a result"} />
        <StatCard label="Related" value={related.data?.length ?? 0} hint="graph edges" />
        <StatCard label="Saved hunts" value={saved.length} hint="local storage" />
      </WidgetGrid>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Panel title="Results" className="xl:col-span-2">
          {typeFacet || tagFacet ? (
            <div className="mb-3 flex flex-wrap gap-1">
              {typeFacet
                ? Object.entries(typeFacet.counts).map(([name, count]) => (
                    <button
                      key={name}
                      type="button"
                      onClick={() => setType(type === name ? undefined : name)}
                      className={`rounded-full border px-2 py-0.5 text-xs ${
                        type === name
                          ? "border-sky-500 bg-sky-500/20 text-sky-300"
                          : "border-slate-700 text-slate-400 hover:bg-slate-800"
                      }`}
                    >
                      {name} · {count}
                    </button>
                  ))
                : null}
              {tagFacet
                ? Object.entries(tagFacet.counts)
                    .slice(0, 8)
                    .map(([name, count]) => (
                      <span
                        key={name}
                        className="rounded-full border border-slate-800 px-2 py-0.5 text-xs text-slate-500"
                      >
                        #{name} · {count}
                      </span>
                    ))
                : null}
            </div>
          ) : null}

          {search.isLoading ? (
            <p className="text-sm text-slate-400">Searching…</p>
          ) : results.length === 0 ? (
            <p className="text-sm text-slate-500">No indicators match.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="th">Value</th>
                    <th className="th">Type</th>
                    <th className="th">Score</th>
                    <th className="th">Last seen</th>
                  </tr>
                </thead>
                <tbody>
                  {results.map((indicator) => (
                    <tr
                      key={indicator.id}
                      onClick={() => setSelected(indicator.id)}
                      className={`cursor-pointer hover:bg-slate-800/60 ${
                        selected === indicator.id ? "bg-slate-800/80" : ""
                      }`}
                    >
                      <td className="td max-w-80 truncate font-mono text-xs">{indicator.value}</td>
                      <td className="td">{indicator.type}</td>
                      <td className="td">{indicator.severity_score.toFixed(1)}</td>
                      <td className="td text-xs text-slate-400">
                        {new Date(indicator.last_seen).toLocaleString()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <div className="space-y-4">
          <Panel title="ATT&CK overlay">
            {detail.data ? (
              <div className="flex flex-wrap gap-1">
                {detail.data.attack_techniques.length === 0 ? (
                  <p className="text-sm text-slate-500">No techniques mapped.</p>
                ) : (
                  detail.data.attack_techniques.map((technique) => (
                    <span
                      key={technique.id}
                      className="rounded-md border border-violet-500/40 bg-violet-500/10 px-2 py-1 text-xs text-violet-300"
                      title={technique.name}
                    >
                      {technique.technique_id} · {technique.tactic ?? "unknown"}
                    </span>
                  ))
                )}
                {detail.data.tags.map((tag) => (
                  <span
                    key={tag.id}
                    className="rounded-md border border-slate-700 px-2 py-1 text-xs text-slate-400"
                  >
                    #{tag.name}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-sm text-slate-500">Select an indicator to see its overlay.</p>
            )}
          </Panel>

          <Panel title="Relationship graph">
            {detail.data ? (
              <RelationshipGraph
                center={detail.data.value}
                related={related.data ?? []}
              />
            ) : (
              <p className="text-sm text-slate-500">Select an indicator to pivot.</p>
            )}
          </Panel>

          <Panel title="Saved hunts">
            {saved.length === 0 ? (
              <p className="text-sm text-slate-500">Nothing saved yet.</p>
            ) : (
              <ul className="space-y-1">
                {saved.map((hunt, index) => (
                  <li key={`${hunt.savedAt}-${index}`}>
                    <button
                      type="button"
                      onClick={() => applyHunt(hunt)}
                      className="w-full rounded-md px-2 py-1 text-left text-sm text-slate-300 hover:bg-slate-800"
                    >
                      {hunt.name}
                      <span className="ml-2 text-xs text-slate-500">
                        {hunt.type ?? "all"} · ≥ {hunt.minScore}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}
