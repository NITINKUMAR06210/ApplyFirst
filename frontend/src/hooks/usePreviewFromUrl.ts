import { useMutation } from "@tanstack/react-query";

import { ApiError, apiFetch } from "@/api/client";
import { useAuthStore } from "@/stores/authStore";

export type JobPreviewResponse = {
  title: string;
  company?: string | null;
  description: string;
  url: string;
  warnings: string[];
};

export function usePreviewFromUrlMutation() {
  const token = useAuthStore((s) => s.token);
  return useMutation({
    mutationFn: async (url: string) => {
      let lastErr: unknown;
      for (let attempt = 1; attempt <= 2; attempt += 1) {
        try {
          return await apiFetch<JobPreviewResponse>("/jobs/preview-from-url", {
            method: "POST",
            token,
            body: JSON.stringify({ url }),
          });
        } catch (err) {
          lastErr = err;
          // Retry only transient upstream failures once.
          if (attempt < 2 && err instanceof ApiError && err.status === 502) {
            await new Promise((resolve) => setTimeout(resolve, 350));
            continue;
          }
          throw err;
        }
      }
      throw lastErr;
    },
  });
}
