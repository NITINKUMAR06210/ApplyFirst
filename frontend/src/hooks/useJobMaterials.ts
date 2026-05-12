import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";

export type JobMaterial = {
  id: string;
  kind: string;
  content: string;
  sent_with_application: boolean;
  created_at: string;
};

export function useJobMaterialsQuery(jobId: string | null) {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["job-materials", token, jobId],
    enabled: Boolean(token && jobId),
    queryFn: () => apiFetch<{ items: JobMaterial[] }>(`/jobs/${jobId}/materials`, { token }),
  });
}

export function useCreateJobMaterialMutation(jobId: string) {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { kind: string; content: string; sent_with_application?: boolean }) =>
      apiFetch<JobMaterial>(`/jobs/${jobId}/materials`, {
        method: "POST",
        token,
        body: JSON.stringify({ sent_with_application: false, ...body }),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["job-materials", token, jobId] });
    },
  });
}
