import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import type { FeedSource, FeedSourceListResponse, FeedSuggestionListResponse } from "@/types/feeds";
import type { JobItem } from "@/types/jobs";
import { useAuthStore } from "@/stores/authStore";

export function useFeedSourcesQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["feed-sources", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<FeedSourceListResponse>("/job-feeds", { token }),
  });
}

export function useFeedSuggestionsQuery(status?: string, minRelevance?: number) {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["feed-suggestions", token, status, minRelevance],
    enabled: Boolean(token),
    queryFn: () => {
      const q = status ? `?status=${encodeURIComponent(status)}` : "";
      const q2 = new URLSearchParams(q.replace(/^\?/, ""));
      if (typeof minRelevance === "number") q2.set("min_relevance", String(minRelevance));
      const suffix = q2.toString() ? `?${q2.toString()}` : "";
      return apiFetch<FeedSuggestionListResponse>(`/job-feeds/suggestions/list${suffix}`, { token });
    },
  });
}

export function useCreateFeedMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { feed_url: string; label?: string | null }) =>
      apiFetch<FeedSource>("/job-feeds", { method: "POST", token, body: JSON.stringify(body) }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["feed-sources"] });
    },
  });
}

export function usePullFeedMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (feedId: string) =>
      apiFetch<{ created_suggestions: number }>(`/job-feeds/${feedId}/pull`, { method: "POST", token }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["feed-suggestions"] });
      await qc.invalidateQueries({ queryKey: ["feed-sources"] });
    },
  });
}

export function usePatchSuggestionMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: "accepted" | "dismissed" }) =>
      apiFetch<{ suggestion_id: string; status: string; job: JobItem | null }>(`/job-feeds/suggestions/${id}`, {
        method: "PATCH",
        token,
        body: JSON.stringify({ status }),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["feed-suggestions"] });
      await qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

export function usePatchFeedMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      patch,
    }: {
      id: string;
      patch: Partial<{ label: string | null; enabled: boolean; poll_interval_seconds: number }>;
    }) =>
      apiFetch<FeedSource>(`/job-feeds/${id}`, { method: "PATCH", token, body: JSON.stringify(patch) }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["feed-sources"] });
    },
  });
}

export function useDeleteFeedMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (feedId: string) => apiFetch<{ deleted: boolean }>(`/job-feeds/${feedId}`, { method: "DELETE", token }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["feed-sources"] });
    },
  });
}
