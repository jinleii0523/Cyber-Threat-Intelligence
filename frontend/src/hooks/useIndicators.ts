"use client";

import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api";
import type { Indicator, Paginated } from "@/types";

export interface IndicatorFilters {
  page?: number;
  page_size?: number;
  type?: string;
  min_score?: number;
  q?: string;
  active?: boolean;
}

function toQueryString(params: IndicatorFilters): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  }
  const encoded = query.toString();
  return encoded ? `?${encoded}` : "";
}

export function useIndicators(filters: IndicatorFilters = {}) {
  return useQuery({
    queryKey: ["indicators", filters],
    queryFn: () => apiFetch<Paginated<Indicator>>(`/indicators${toQueryString(filters)}`),
  });
}

export function useIndicator(id: string | null) {
  return useQuery({
    queryKey: ["indicator", id],
    queryFn: () => apiFetch<Indicator>(`/indicators/${id}`),
    enabled: id !== null,
  });
}

export function useRelatedIndicators(id: string | null) {
  return useQuery({
    queryKey: ["indicator", id, "related"],
    queryFn: () => apiFetch<{ id: string; value: string; type: string; severity_score: number }[]>(
      `/indicators/${id}/related`,
    ),
    enabled: id !== null,
  });
}
