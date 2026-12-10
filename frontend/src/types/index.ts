export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface IndicatorSummary {
  id: string;
  value: string;
  type: string;
  severity_score: number;
  confidence: number;
  last_seen: string;
}

export interface IndicatorSource {
  id: string;
  source_name: string;
  source_url?: string | null;
  first_seen: string;
  last_seen: string;
}

export interface Tag {
  id: string;
  name: string;
}

export interface Technique {
  id: string;
  technique_id: string;
  name: string;
  tactic?: string | null;
}

export interface Indicator extends IndicatorSummary {
  description?: string | null;
  country?: string | null;
  first_seen: string;
  expires_at?: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  sources: IndicatorSource[];
  tags: Tag[];
  attack_techniques: Technique[];
}

export interface Alert {
  id: string;
  indicator_id: string;
  severity: string;
  score: number;
  title: string;
  message?: string | null;
  status: string;
  assigned_to?: string | null;
  created_at: string;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
}

export interface IncidentTimelineEntry {
  id: string;
  entry_type: string;
  content: string;
  actor_id?: string | null;
  created_at: string;
}

export interface Incident {
  id: string;
  title: string;
  description?: string | null;
  severity: string;
  status: string;
  assigned_to?: string | null;
  created_by?: string | null;
  created_at: string;
  updated_at: string;
  closed_at?: string | null;
  timeline: IncidentTimelineEntry[];
}

export interface Report {
  id: string;
  name: string;
  report_type: string;
  parameters: Record<string, unknown>;
  file_path?: string | null;
  status: string;
  generated_by?: string | null;
  created_at: string;
}

export interface Feed {
  id: string;
  name: string;
  feed_type: string;
  enabled: boolean;
  interval_minutes: number;
  last_polled_at?: string | null;
  last_status?: string | null;
  last_error?: string | null;
}

export interface SearchFacet {
  name: string;
  counts: Record<string, number>;
}

export interface SearchResponse {
  query: string;
  total: number;
  items: IndicatorSummary[];
  facets: SearchFacet[];
}

export interface User {
  id: string;
  email: string;
  full_name?: string | null;
  is_active: boolean;
  is_superuser: boolean;
  created_at: string;
  roles: { id: string; name: string }[];
}

export interface AlertEvent {
  event: string;
  alert_id?: string;
  indicator_id?: string;
  value?: string;
  type?: string;
  severity?: string;
  score?: number;
  title?: string;
  created_at?: string;
  user?: string;
}

export interface GeoDatum {
  country: string;
  count: number;
  avgScore: number;
}
