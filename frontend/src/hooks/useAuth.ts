import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { COOKIE_SESSION_TOKEN, useAuthStore } from "@/stores/authStore";
import type { TokenResponse, UserPublic } from "@/types/api";

export function useMe() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["me", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<UserPublic>("/auth/me", { token }),
  });
}

export function useLoginMutation() {
  const setToken = useAuthStore((s) => s.setToken);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; password: string }) =>
      apiFetch<TokenResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: async () => {
      setToken(COOKIE_SESSION_TOKEN);
      await qc.invalidateQueries({ queryKey: ["me"] });
    },
  });
}

export function useRegisterMutation() {
  const setToken = useAuthStore((s) => s.setToken);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; password: string }) =>
      apiFetch<TokenResponse>("/auth/register", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: async () => {
      setToken(COOKIE_SESSION_TOKEN);
      await qc.invalidateQueries({ queryKey: ["me"] });
    },
  });
}

export function useLogout() {
  const setToken = useAuthStore((s) => s.setToken);
  const qc = useQueryClient();
  return async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      /* ignore logout network failures; clear client state anyway */
    }
    setToken(null);
    qc.removeQueries({ queryKey: ["me"] });
    qc.removeQueries({ queryKey: ["llm-settings"] });
  };
}
