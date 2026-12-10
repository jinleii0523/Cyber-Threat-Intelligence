"use client";

import dynamic from "next/dynamic";
import { useMemo } from "react";

import type { GeoDatum } from "@/types";

const GeoMap = dynamic(() => import("./geo-map"), {
  ssr: false,
  loading: () => (
    <div className="flex h-72 items-center justify-center rounded-lg border border-slate-800 text-sm text-slate-500">
      Loading map…
    </div>
  ),
});

const CENTROIDS: Record<string, [number, number]> = {
  US: [39, -98],
  CA: [56, -106],
  BR: [-10, -55],
  GB: [54, -2],
  FR: [46, 2],
  DE: [51, 10],
  NL: [52, 5],
  ES: [40, -4],
  IT: [42, 12],
  UA: [48, 31],
  TR: [39, 35],
  RU: [60, 100],
  CN: [35, 105],
  IN: [21, 78],
  JP: [36, 138],
  KR: [36, 128],
  SG: [1.35, 103.8],
  VN: [16, 106],
  IR: [32, 53],
  KP: [40, 127],
  AU: [-25, 133],
  ZA: [-29, 24],
};

export function GeoHeatmap({ data }: { data: GeoDatum[] }) {
  const points = useMemo(
    () =>
      data
        .filter((datum) => CENTROIDS[datum.country] !== undefined)
        .map((datum) => ({ ...datum, position: CENTROIDS[datum.country] })),
    [data],
  );

  if (data.length === 0) {
    return (
      <p className="py-6 text-sm text-slate-500">
        No geographic enrichment data yet. Poll a feed or run the seed script.
      </p>
    );
  }

  return (
    <div className="space-y-3">
      {points.length > 0 ? <GeoMap points={points} /> : null}
      <ul className="grid grid-cols-2 gap-2 md:grid-cols-4">
        {data.slice(0, 8).map((datum) => (
          <li
            key={datum.country}
            className="flex items-center justify-between rounded-md border border-slate-800 bg-slate-900/60 px-2 py-1 text-xs"
          >
            <span className="font-mono text-slate-300">{datum.country || "??"}</span>
            <span className="text-slate-400">
              {datum.count} · {datum.avgScore.toFixed(0)}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
