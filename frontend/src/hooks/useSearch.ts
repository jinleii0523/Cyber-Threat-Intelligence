"use client";

import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api";
import type { SearchResponse } from "@/types";

export function useSearch(q: string, type?: string, minScore?: number) {
  const params = new URLSearchParams({ size: "50" });
  if (q) params.set("q", q);
  if (type) params.set("type", type);
  if (minScore !== undefined) params.set("min_score", String(minScore));
  return useQuery({
    queryKey: ["search", q, type, minScore],
    queryFn: () => apiFetch<SearchResponse>(`/search?${params.toString()}`),
  });
}
