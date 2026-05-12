import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";

export type AssistedRun = {
  id: string;
  status: string;
  target_domain?: string | null;
  plan_json?: Record<string, unknown> | null;
  consent_at?: string | null;
  confirmed_at?: string | null;
  finished_at?: string | null;
  error?: string | null;
  created_at: string;
};

export function useAssistedDryRunMutation(jobId: string) {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiFetch<{ plan: Record<string, unknown>; run_id: string | null }>(`/jobs/${jobId}/assisted-apply/dry-run`, {
        method: "POST",
        token,
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["assisted-runs", token, jobId] });
      await qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

export function useAssistedConfirmMutation(jobId: string) {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { idempotency_key: string; consent_acknowledged: boolean }) =>
      apiFetch<AssistedRun>(`/jobs/${jobId}/assisted-apply/confirm`, {
        method: "POST",
        token,
        body: JSON.stringify(body),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["assisted-runs", token, jobId] });
      await qc.invalidateQueries({ queryKey: ["apply-audit", token, jobId] });
      await qc.invalidateQueries({ queryKey: ["monitoring-analytics"] });
    },
  });
}

export function useAssistedRunsQuery(jobId: string | null) {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["assisted-runs", token, jobId],
    enabled: Boolean(token && jobId),
    queryFn: () => apiFetch<{ items: AssistedRun[] }>(`/jobs/${jobId}/assisted-apply/runs`, { token }),
  });
}

export function useAssistedPolicyQuery(jobId: string | null) {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["assisted-policy", token, jobId],
    enabled: Boolean(token && jobId),
    queryFn: () =>
      apiFetch<{
        target_domain?: string | null;
        domain_allowed: boolean;
        weekly_limit: number;
        weekly_used: number;
        min_job_score: number;
        latest_job_score?: number | null;
      }>(`/jobs/${jobId}/assisted-apply/policy`, { token }),
  });
}
