"use client";

import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/lib/api";
import type { Incident, Paginated } from "@/types";

export function useIncidents() {
  return useQuery({
    queryKey: ["incidents"],
    queryFn: () => apiFetch<Paginated<Incident>>("/incidents?page_size=50"),
  });
}

export function useIncident(id: string | null) {
  return useQuery({
    queryKey: ["incident", id],
    queryFn: () => apiFetch<Incident>(`/incidents/${id}`),
    enabled: id !== null,
  });
}
