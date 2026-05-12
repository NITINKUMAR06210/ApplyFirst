import { useMutation, useQuery } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";
import type { MatchingFeedbackRequest, MatchingRequest, MatchingResponse } from "@/types/matching";

export function useMatchScoreMutation() {
  const token = useAuthStore((s) => s.token);
  return useMutation({
    mutationFn: (body: MatchingRequest) =>
      apiFetch<MatchingResponse>("/matching/score", {
        method: "POST",
        token,
        body: JSON.stringify(body),
      }),
  });
}

export function useCompareMultipleMutation() {
  const token = useAuthStore((s) => s.token);
  return useMutation({
    mutationFn: (payload: { job_ids: string[]; use_llm: boolean }) =>
      apiFetch<MatchingResponse[]>("/matching/compare-multiple", {
        method: "POST",
        token,
        body: JSON.stringify(payload),
      }),
  });
}

export function useMatchingFeedbackMutation() {
  const token = useAuthStore((s) => s.token);
  return useMutation({
    mutationFn: (payload: MatchingFeedbackRequest) =>
      apiFetch<{ id: string }>("/matching/feedback", {
        method: "POST",
        token,
        body: JSON.stringify(payload),
      }),
  });
}

export function useMatchingRecordsQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["matching-records", token],
    enabled: Boolean(token),
    queryFn: () =>
      apiFetch<Array<{ id: string; job_posting_id: string; overall_score: number; explanation: string; created_at: string }>>(
        "/matching/records",
        { token },
      ),
  });
}
