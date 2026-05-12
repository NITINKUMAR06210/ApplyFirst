import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch, apiUploadFile } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";
import type { ProfileResponse, ProfileStructured } from "@/types/profile";

export function useProfileQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["profile", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<ProfileResponse>("/profile", { token }),
  });
}

export function useProfilePutMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (structured: ProfileStructured) =>
      apiFetch<ProfileResponse>("/profile", {
        method: "PUT",
        token,
        body: JSON.stringify({ structured }),
      }),
    onSuccess: async (data) => {
      if (token) qc.setQueryData<ProfileResponse>(["profile", token], data);
      await qc.invalidateQueries({ queryKey: ["profile"] });
    },
  });
}

export function useResumeUploadMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => apiUploadFile<ProfileResponse>("/profile/resume", file, token),
    onSuccess: async (data) => {
      if (token) qc.setQueryData<ProfileResponse>(["profile", token], data);
      await qc.invalidateQueries({ queryKey: ["profile"] });
    },
  });
}

export function useReparseMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiFetch<ProfileResponse>("/profile/reparse", {
        method: "POST",
        token,
      }),
    onSuccess: async (data) => {
      if (token) qc.setQueryData<ProfileResponse>(["profile", token], data);
      await qc.invalidateQueries({ queryKey: ["profile"] });
    },
  });
}

export function useDeleteResumeMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiFetch<ProfileResponse>("/profile/resume", {
        method: "DELETE",
        token,
      }),
    onSuccess: async (data) => {
      if (token) qc.setQueryData<ProfileResponse>(["profile", token], data);
      await qc.invalidateQueries({ queryKey: ["profile"] });
    },
  });
}

export function useDeleteSnapshotMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (snapshotId: string) =>
      apiFetch<ProfileResponse>(`/profile/history/${snapshotId}`, {
        method: "DELETE",
        token,
      }),
    onSuccess: async (data) => {
      if (token) qc.setQueryData<ProfileResponse>(["profile", token], data);
      await qc.invalidateQueries({ queryKey: ["profile"] });
    },
  });
}
