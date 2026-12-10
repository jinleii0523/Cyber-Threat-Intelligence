"use client";

import { useMemo } from "react";

import { TrendChart, TypePie, ScoreBar } from "@/components/charts";
import { GeoHeatmap } from "@/components/geo-heatmap";
import { Panel, StatCard, WidgetGrid } from "@/components/widget-grid";
import { useIndicators } from "@/hooks/useIndicators";
import type { Indicator } from "@/types";

export default function ExecutiveDashboard() {
  const { data, isLoading, error } = useIndicators({ page_size: 200 });

  const metrics = useMemo(() => {
    const indicators: Indicator[] = data?.items ?? [];
    const total = indicators.length;
    const avgScore = total
      ? indicators.reduce((sum, indicator) => sum + indicator.severity_score, 0) / total
      : 0;
    const critical = indicators.filter((indicator) => indicator.severity_score >= 80).length;
    const active = indicators.filter((indicator) => indicator.is_active).length;

    const byType = new Map<string, number>();
    const byCountry = new Map<string, { count: number; totalScore: number }>();
    const byDay = new Map<string, number>();

    for (const indicator of indicators) {
      byType.set(indicator.type, (byType.get(indicator.type) ?? 0) + 1);
      if (indicator.country) {
        const entry = byCountry.get(indicator.country) ?? { count: 0, totalScore: 0 };
        entry.count += 1;
        entry.totalScore += indicator.severity_score;
        byCountry.set(indicator.country, entry);
      }
      const day = indicator.first_seen.slice(0, 10);
      byDay.set(day, (byDay.get(day) ?? 0) + 1);
    }

    return {
      total,
      avgScore,
      critical,
      active,
      typeData: [...byType.entries()]
        .map(([name, value]) => ({ name, value }))
        .sort((a, b) => b.value - a.value),
      geoData: [...byCountry.entries()]
        .map(([country, entry]) => ({
          country,
          count: entry.count,
          avgScore: entry.totalScore / entry.count,
        }))
        .sort((a, b) => b.count - a.count),
      trend: [...byDay.entries()]
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([date, count]) => ({ date, count })),
      topRisk: [...indicators]
        .sort((a, b) => b.severity_score - a.severity_score)
        .slice(0, 8)
        .map((indicator) => ({
          name:
            indicator.value.length > 22
              ? `${indicator.value.slice(0, 22)}…`
              : indicator.value,
          score: indicator.severity_score,
        })),
    };
  }, [data]);

  if (isLoading) return <p className="text-slate-400">Loading executive metrics…</p>;
  if (error) return <p className="text-red-400">Failed to load indicators: {error.message}</p>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-semibold">Executive overview</h1>
        <p className="text-sm text-slate-400">
          Risk posture, threat mix and geographic exposure across the indicator estate.
        </p>
      </div>

      <WidgetGrid>
        <StatCard label="Indicators" value={metrics.total} hint={`${metrics.active} active`} />
        <StatCard
          label="Average risk score"
          value={metrics.avgScore.toFixed(1)}
          hint="0–100 weighted score"
        />
        <StatCard label="Critical" value={metrics.critical} hint="score ≥ 80" />
        <StatCard label="Countries" value={metrics.geoData.length} hint="from enrichment" />
      </WidgetGrid>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Panel title="Indicator intake (by first seen)">
          <TrendChart data={metrics.trend} />
        </Panel>
        <Panel title="Threat mix by type">
          <TypePie data={metrics.typeData} />
        </Panel>
        <Panel title="Top risk indicators">
          <ScoreBar data={metrics.topRisk} />
        </Panel>
        <Panel title="Geographic heatmap">
          <GeoHeatmap data={metrics.geoData} />
        </Panel>
      </div>
    </div>
  );
}
