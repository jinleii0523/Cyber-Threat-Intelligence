"use client";

import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api";
import type { Alert, Paginated } from "@/types";

export function useAlerts(status?: string, severity?: string) {
  const params = new URLSearchParams({ page_size: "50" });
  if (status) params.set("status", status);
  if (severity) params.set("severity", severity);
  return useQuery({
    queryKey: ["alerts", status, severity],
    queryFn: () => apiFetch<Paginated<Alert>>(`/alerts?${params.toString()}`),
    refetchInterval: 15_000,
  });
}
