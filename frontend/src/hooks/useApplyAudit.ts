import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";

export type ApplyAuditRow = {
  id: string;
  action: string;
  detail?: Record<string, unknown> | null;
  created_at: string;
};

export function useApplyAuditQuery(jobId: string | null) {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["apply-audit", token, jobId],
    enabled: Boolean(token && jobId),
    queryFn: () => apiFetch<{ items: ApplyAuditRow[] }>(`/jobs/${jobId}/apply-audit`, { token }),
  });
}

export function useCreateApplyAuditMutation(jobId: string) {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { action: string; detail?: Record<string, unknown> | null }) =>
      apiFetch<ApplyAuditRow>(`/jobs/${jobId}/apply-audit`, {
        method: "POST",
        token,
        body: JSON.stringify(body),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["apply-audit", token, jobId] });
    },
  });
}
