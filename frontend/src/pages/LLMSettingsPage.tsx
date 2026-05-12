import { FormEvent, useEffect, useState } from "react";
import { Navigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useLlmSettingsDeleteMutation,
  useLlmSettingsQuery,
  useLlmSettingsTestMutation,
  useLlmSettingsUpsertMutation,
} from "@/hooks/useLlmSettings";
import { useAuthStore } from "@/stores/authStore";

const PROVIDERS = ["openai", "anthropic", "groq", "custom"] as const;

export function LLMSettingsPage() {
  const token = useAuthStore((s) => s.token);
  const query = useLlmSettingsQuery();
  const upsert = useLlmSettingsUpsertMutation();
  const remove = useLlmSettingsDeleteMutation();
  const testConn = useLlmSettingsTestMutation();

  const [provider, setProvider] = useState<string>("openai");
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (!query.data?.configured) return;
    if (query.data.provider) setProvider(query.data.provider);
    setBaseUrl(query.data.base_url ?? "");
    setModel(query.data.model ?? "");
  }, [query.data]);

  if (!token) return <Navigate to="/login" replace />;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    try {
      await upsert.mutateAsync({
        provider,
        ...(apiKey.trim() ? { api_key: apiKey.trim() } : {}),
        base_url: baseUrl.trim() ? baseUrl.trim() : null,
        model: model.trim() ? model.trim() : null,
      });
      setApiKey("");
      setSuccess("Saved. Your full API key is not shown again after this.");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Could not save settings");
    }
  }

  async function onDelete() {
    setError(null);
    setSuccess(null);
    try {
      await remove.mutateAsync();
      setSuccess("Credentials cleared.");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Could not delete settings");
    }
  }

  return (
    <div className="mx-auto max-w-xl space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">LLM settings</h1>
        <p className="mt-2 text-muted-foreground">
          Keys are encrypted at rest with Fernet (see backend notes). Use any compatible provider; optional base URL
          supports proxies or self-hosted gateways. Use the API root (e.g. Groq:{" "}
          <span className="font-mono text-xs">https://api.groq.com/openai/v1</span>), not the full{" "}
          <span className="font-mono text-xs">…/chat/completions</span> URL.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Provider credentials</CardTitle>
          <CardDescription>
            Status:{" "}
            {query.isLoading
              ? "Loading…"
              : query.data?.configured
                ? `configured (${query.data.provider ?? "unknown"}${
                    query.data.key_last4 ? `, key …${query.data.key_last4}` : ""
                  })`
                : "not configured"}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {query.data?.warning && (
            <p className="mb-4 rounded-md border border-amber-500/50 bg-amber-500/10 p-3 text-sm text-amber-900 dark:text-amber-100">
              {query.data.warning}
            </p>
          )}
          <form className="space-y-4" onSubmit={onSubmit}>
            <div className="space-y-2">
              <Label htmlFor="provider">Provider</Label>
              <select
                id="provider"
                className="flex h-9 w-full rounded-md border border-input bg-transparent px-3 py-1 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                value={provider}
                onChange={(e) => setProvider(e.target.value)}
              >
                {PROVIDERS.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="apiKey">API key</Label>
              <Input
                id="apiKey"
                type="password"
                autoComplete="off"
                placeholder="Paste key — not echoed after save"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
              />
              <p className="text-xs text-muted-foreground">
                Leave blank to keep the existing encrypted key; paste a new key only when rotating credentials.
              </p>
            </div>
            <div className="space-y-2">
              <Label htmlFor="baseUrl">Base URL (optional)</Label>
              <Input
                id="baseUrl"
                type="url"
                placeholder="https://api.openai.com/v1"
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="model">Default model (optional)</Label>
              <Input id="model" placeholder="gpt-4o-mini" value={model} onChange={(e) => setModel(e.target.value)} />
            </div>
            {error && <p className="text-sm text-destructive">{error}</p>}
            {success && <p className="text-sm text-green-700 dark:text-green-400">{success}</p>}
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={upsert.isPending || (!query.data?.configured && !apiKey.trim())}>
                {upsert.isPending ? "Saving…" : "Save"}
              </Button>
              <Button
                type="button"
                variant="secondary"
                disabled={testConn.isPending || !query.data?.configured}
                onClick={() => {
                  setError(null);
                  setSuccess(null);
                  testConn.mutate(undefined, {
                    onSuccess: (r) => setSuccess(`Connection OK. Model reply preview: ${r.reply_preview}`),
                    onError: (err) => setError(err instanceof ApiError ? err.detail : "Test failed"),
                  });
                }}
              >
                {testConn.isPending ? "Testing…" : "Test connection"}
              </Button>
              <Button type="button" variant="destructive" disabled={remove.isPending || !query.data?.configured} onClick={onDelete}>
                {remove.isPending ? "Clearing…" : "Clear stored key"}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
