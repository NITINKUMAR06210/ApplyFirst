import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";

export type EmailConnection = {
  id: string;
  provider: string;
  label?: string | null;
  imap_host?: string | null;
  imap_port: number;
  imap_use_ssl: boolean;
  username?: string | null;
  enabled: boolean;
  last_sync_at?: string | null;
  last_error?: string | null;
  created_at: string;
};

export type EmailMessage = {
  id: string;
  connection_id: string;
  subject?: string | null;
  from_address?: string | null;
  snippet?: string | null;
  received_at: string;
  job_posting_id?: string | null;
  link_status: string;
  classification?: Record<string, unknown> | null;
};

export function useEmailConnectionsQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["email-connections", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<{ items: EmailConnection[] }>("/email-connections", { token }),
  });
}

export function useEmailMessagesQuery() {
  const token = useAuthStore((s) => s.token);
  return useQuery({
    queryKey: ["email-messages", token],
    enabled: Boolean(token),
    queryFn: () => apiFetch<{ items: EmailMessage[] }>("/email-connections/messages", { token }),
  });
}

export function useCreateEmailConnectionMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      imap_host: string;
      username: string;
      password: string;
      label?: string | null;
      imap_port?: number;
      imap_use_ssl?: boolean;
    }) =>
      apiFetch<EmailConnection>("/email-connections", {
        method: "POST",
        token,
        body: JSON.stringify({ provider: "imap", imap_port: 993, imap_use_ssl: true, ...body }),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["email-connections"] });
      await qc.invalidateQueries({ queryKey: ["monitoring-analytics"] });
    },
  });
}

export function useDeleteEmailConnectionMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiFetch<{ deleted: boolean }>(`/email-connections/${id}`, { method: "DELETE", token }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["email-connections"] });
      await qc.invalidateQueries({ queryKey: ["email-messages"] });
    },
  });
}

export function usePatchEmailMessageMutation() {
  const token = useAuthStore((s) => s.token);
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { id: string; job_posting_id?: string | null; link_status?: string | null }) =>
      apiFetch<EmailMessage>(`/email-connections/messages/${payload.id}`, {
        method: "PATCH",
        token,
        body: JSON.stringify({
          job_posting_id: payload.job_posting_id ?? null,
          link_status: payload.link_status ?? undefined,
        }),
      }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["email-messages"] });
      await qc.invalidateQueries({ queryKey: ["monitoring-analytics"] });
    },
  });
}
