import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";
import type { LLMSettingsPublic, LLMSettingsUpsert } from "@/types/api";

export function useLlmSettingsQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["llm-settings", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<LLMSettingsPublic>("/llm-settings", { token }),
  });
}

export function useLlmSettingsUpsertMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: LLMSettingsUpsert) =>
      apiFetch<LLMSettingsPublic>("/llm-settings", {
        method: "PUT",
        token,
        body: JSON.stringify(body),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["llm-settings"] });
    },
  });
}

export function useLlmSettingsDeleteMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiFetch<void>("/llm-settings", {
        method: "DELETE",
        token,
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["llm-settings"] });
    },
  });
}

export function useLlmSettingsTestMutation() {
  const token = useAuthStore((s) => s.token);
  return useMutation({
    mutationFn: () =>
      apiFetch<{ ok: boolean; reply_preview: string }>("/llm-settings/test-connection", {
        method: "POST",
        token,
      }),
  });
}
