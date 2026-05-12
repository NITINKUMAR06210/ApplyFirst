import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";

export type MonitoringEvent = {
  id: string;
  job_posting_id?: string | null;
  channel: string;
  summary: string;
  occurred_at: string;
  extra?: Record<string, unknown> | null;
};

export type MonitoringAnalytics = {
  pipeline_by_status: Record<string, number>;
  email_messages_total: number;
  email_messages_linked: number;
  assisted_apply_runs_total: number;
  assisted_apply_runs_completed: number;
};

export type MonitoringAlerts = {
  stale_connection_ids: string[];
  error_connection_ids: string[];
  stale_count: number;
  error_count: number;
};

export function useMonitoringAnalyticsQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["monitoring-analytics", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<MonitoringAnalytics>("/monitoring/analytics", { token }),
  });
}

export function useMonitoringSummaryQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["monitoring-summary", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<{ total_events: number; linked_to_jobs: number }>("/monitoring/summary", { token }),
  });
}

export function useMonitoringAlertsQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["monitoring-alerts", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<MonitoringAlerts>("/monitoring/alerts", { token }),
  });
}

export function useMonitoringEventsQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["monitoring-events", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<{ items: MonitoringEvent[] }>("/monitoring/events", { token }),
  });
}

export function useCreateMonitoringEventMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      job_posting_id?: string | null;
      channel?: string;
      summary: string;
      occurred_at?: string | null;
      extra?: Record<string, unknown> | null;
    }) =>
      apiFetch<MonitoringEvent>("/monitoring/events", {
        method: "POST",
        token,
        body: JSON.stringify(body),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["monitoring-events"] });
      await qc.invalidateQueries({ queryKey: ["monitoring-summary"] });
      await qc.invalidateQueries({ queryKey: ["monitoring-analytics"] });
    },
  });
}
