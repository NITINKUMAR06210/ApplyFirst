import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";
import type { JobItem, JobListResponse } from "@/types/jobs";

export type JobsListFilters = {
  pipeline_status?: string;
  sort?: "created_at" | "applied_at" | "updated_at";
  order?: "asc" | "desc";
};

export function useJobsQuery(filters?: JobsListFilters) {
  const token = useAuthStore((s) => s.token);
  const qs = new URLSearchParams();
  if (filters?.pipeline_status) qs.set("pipeline_status", filters.pipeline_status);
  if (filters?.sort) qs.set("sort", filters.sort);
  if (filters?.order) qs.set("order", filters.order);
  const suffix = qs.toString() ? `?${qs}` : "";
  return useQuery({
    queryKey: ["jobs", token, filters],
    enabled: Boolean(token),
    queryFn: () => apiFetch<JobListResponse>(`/jobs${suffix}`, { token }),
  });
}

export function useCreateJobMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Omit<JobItem, "id" | "created_at" | "updated_at">) =>
      apiFetch<JobItem>("/jobs", { method: "POST", token, body: JSON.stringify(body) }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

export function useUpdateJobMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, patch }: { id: string; patch: Partial<JobItem> }) =>
      apiFetch<JobItem>(`/jobs/${id}`, { method: "PATCH", token, body: JSON.stringify(patch) }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}
