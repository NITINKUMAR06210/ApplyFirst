import { FormEvent, useMemo, useState } from "react";
import { Navigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { JobPipelineCard } from "@/components/JobPipelineCard";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  useCreateFeedMutation,
  useDeleteFeedMutation,
  useFeedSourcesQuery,
  useFeedSuggestionsQuery,
  usePatchFeedMutation,
  usePatchSuggestionMutation,
  usePullFeedMutation,
} from "@/hooks/useFeeds";
import { useJobsQuery, useCreateJobMutation, JobsListFilters } from "@/hooks/useJobs";
import { usePreviewFromUrlMutation } from "@/hooks/usePreviewFromUrl";
import { useAuthStore } from "@/stores/authStore";

export function PipelinePage() {
  const token = useAuthStore((s) => s.token);
  const [filters, setFilters] = useState<JobsListFilters>({ sort: "created_at", order: "desc" });
  const jobsQ = useJobsQuery(filters);
  const createMut = useCreateJobMutation();
  const previewMut = usePreviewFromUrlMutation();
  const feedsQ = useFeedSourcesQuery();
  const [minRelevance, setMinRelevance] = useState(0.75);
  const sugQ = useFeedSuggestionsQuery("pending", minRelevance);
  const createFeed = useCreateFeedMutation();
  const pullFeed = usePullFeedMutation();
  const patchSug = usePatchSuggestionMutation();
  const deleteFeed = useDeleteFeedMutation();
  const patchFeed = usePatchFeedMutation();

  const [title, setTitle] = useState("");
  const [company, setCompany] = useState("");
  const [desc, setDesc] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const [importUrl, setImportUrl] = useState("");
  const [previewTitle, setPreviewTitle] = useState("");
  const [previewCompany, setPreviewCompany] = useState("");
  const [previewDesc, setPreviewDesc] = useState("");
  const [previewResolvedUrl, setPreviewResolvedUrl] = useState("");
  const [previewWarnings, setPreviewWarnings] = useState<string[]>([]);
  const [importErr, setImportErr] = useState<string | null>(null);

  const [feedUrl, setFeedUrl] = useState("");
  const [feedLabel, setFeedLabel] = useState("");
  const [feedErr, setFeedErr] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"list" | "kanban">("list");

  const statusFilterOptions = useMemo(
    () => ["", "discovered", "matched", "applied", "interview", "rejected", "offer"],
    [],
  );

  if (!token) return <Navigate to="/login" replace />;

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      await createMut.mutateAsync({
        title,
        company: company || null,
        source: "manual",
        url: null,
        description: desc,
        pipeline_status: "discovered",
        notes: null,
      });
      setTitle("");
      setCompany("");
      setDesc("");
    } catch (e) {
      setErr(e instanceof ApiError ? e.detail : "Failed to create job");
    }
  }

  async function runPreview(e: FormEvent) {
    e.preventDefault();
    setImportErr(null);
    setPreviewWarnings([]);
    try {
      const out = await previewMut.mutateAsync(importUrl.trim());
      setPreviewTitle(out.title);
      setPreviewCompany(out.company ?? "");
      setPreviewDesc(out.description);
      setPreviewResolvedUrl(out.url);
      setPreviewWarnings(out.warnings ?? []);
    } catch (e) {
      setImportErr(e instanceof ApiError ? e.detail : "Import preview failed");
    }
  }

  async function commitImport(e: FormEvent) {
    e.preventDefault();
    setImportErr(null);
    try {
      await createMut.mutateAsync({
        title: previewTitle.trim() || "Untitled posting",
        company: previewCompany.trim() || null,
        source: "url_import",
        url: previewResolvedUrl || importUrl.trim(),
        description: previewDesc,
        pipeline_status: "discovered",
        notes: null,
      });
      setImportUrl("");
      setPreviewTitle("");
      setPreviewCompany("");
      setPreviewDesc("");
      setPreviewResolvedUrl("");
      setPreviewWarnings([]);
    } catch (e) {
      setImportErr(e instanceof ApiError ? e.detail : "Failed to save imported job");
    }
  }

  const previewChars = previewDesc.trim().length;
  const previewLikelyIncomplete = previewChars > 0 && previewChars < 400;

  async function onAddFeed(e: FormEvent) {
    e.preventDefault();
    setFeedErr(null);
    try {
      await createFeed.mutateAsync({ feed_url: feedUrl.trim(), label: feedLabel.trim() || null });
      setFeedUrl("");
      setFeedLabel("");
    } catch (e) {
      setFeedErr(e instanceof ApiError ? e.detail : "Could not add feed");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">Pipeline</h1>
        <p className="mt-2 text-muted-foreground">
          Manual jobs, URL import with preview, RSS suggestions, CRM fields, tailoring drafts, monitoring hooks, and audit-friendly assisted-apply logs.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Import from URL</CardTitle>
          <CardDescription>Fetches public HTML (robots.txt respected). Review and edit before saving.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={runPreview}>
            <div className="flex-1 space-y-2">
              <Label>Posting URL</Label>
              <Input value={importUrl} onChange={(e) => setImportUrl(e.target.value)} placeholder="https://..." required />
            </div>
            <Button type="submit" variant="secondary" disabled={previewMut.isPending}>
              {previewMut.isPending ? "Fetching…" : "Preview"}
            </Button>
          </form>
          {importErr ? <p className="text-sm text-destructive">{importErr}</p> : null}
          {previewWarnings.length ? (
            <ul className="text-sm text-amber-700 dark:text-amber-400">
              {previewWarnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          ) : null}
          {(previewDesc || previewTitle) && (
            <form className="space-y-3 border-t pt-4" onSubmit={commitImport}>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-2">
                  <Label>Title</Label>
                  <Input value={previewTitle} onChange={(e) => setPreviewTitle(e.target.value)} required />
                </div>
                <div className="space-y-2">
                  <Label>Company</Label>
                  <Input value={previewCompany} onChange={(e) => setPreviewCompany(e.target.value)} />
                </div>
              </div>
              <div className="space-y-2">
                <Label>Description</Label>
                <Textarea rows={10} value={previewDesc} onChange={(e) => setPreviewDesc(e.target.value)} required />
                <p className="text-xs text-muted-foreground">
                  Extracted text length: {previewChars} characters.
                  {previewLikelyIncomplete ? " This may be incomplete; paste full JD for better matching." : ""}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={createMut.isPending}>
                  {createMut.isPending ? "Saving…" : "Save to pipeline"}
                </Button>
                <Button type="button" variant="outline" disabled={previewMut.isPending} onClick={() => setPreviewDesc("")}>
                  Clear description
                </Button>
                <Button type="button" variant="outline" disabled={previewMut.isPending} onClick={() => setPreviewWarnings([])}>
                  Dismiss warnings
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>RSS / Atom feeds (suggestions)</CardTitle>
          <CardDescription>
            Pull entries as pending suggestions; background worker also polls enabled feeds when Redis and the arq worker are running.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <form className="flex flex-col gap-3 sm:flex-row sm:items-end" onSubmit={onAddFeed}>
            <div className="flex-1 space-y-2">
              <Label>Feed URL</Label>
              <Input value={feedUrl} onChange={(e) => setFeedUrl(e.target.value)} placeholder="https://example.com/jobs.xml" required />
            </div>
            <div className="w-full space-y-2 sm:w-48">
              <Label>Label</Label>
              <Input value={feedLabel} onChange={(e) => setFeedLabel(e.target.value)} />
            </div>
            <Button type="submit" disabled={createFeed.isPending}>
              Add feed
            </Button>
          </form>
          {feedErr ? <p className="text-sm text-destructive">{feedErr}</p> : null}

          <div className="space-y-2">
            {(feedsQ.data?.items ?? []).map((f) => (
              <div key={f.id} className="flex flex-col gap-2 rounded-md border px-3 py-2 text-sm sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <span className="font-medium">{f.label || f.feed_url}</span>
                  <p className="text-xs text-muted-foreground">
                    Poll every {f.poll_interval_seconds ?? 3600}s · Next{" "}
                    {f.next_scheduled_at ? new Date(f.next_scheduled_at).toLocaleString() : "—"}
                  </p>
                  {f.last_error ? <span className="text-destructive">· {f.last_error}</span> : null}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Input
                    className="h-8 w-28"
                    type="number"
                    min={60}
                    defaultValue={f.poll_interval_seconds ?? 3600}
                    onBlur={(e) => {
                      const v = Number.parseInt(e.target.value, 10);
                      if (Number.isFinite(v) && v >= 60) {
                        void patchFeed.mutateAsync({ id: f.id, patch: { poll_interval_seconds: v } });
                      }
                    }}
                  />
                  <Button type="button" size="sm" variant="outline" disabled={pullFeed.isPending} onClick={() => void pullFeed.mutateAsync(f.id)}>
                    Pull now
                  </Button>
                  <Button type="button" size="sm" variant="ghost" disabled={deleteFeed.isPending} onClick={() => void deleteFeed.mutateAsync(f.id)}>
                    Remove
                  </Button>
                </div>
              </div>
            ))}
          </div>

          <div className="border-t pt-4">
            <div className="mb-2 flex flex-wrap items-end gap-3">
              <p className="text-sm font-medium">Pending suggestions</p>
              <div className="space-y-1">
                <Label className="text-xs">Min relevance</Label>
                <Input
                  className="h-8 w-28"
                  type="number"
                  step="0.05"
                  min="0"
                  max="1"
                  value={minRelevance}
                  onChange={(e) => setMinRelevance(Number(e.target.value) || 0)}
                />
              </div>
            </div>
            <div className="space-y-2">
              {(sugQ.data?.items ?? []).length === 0 ? (
                <p className="text-sm text-muted-foreground">None yet — add a feed and pull.</p>
              ) : (
                (sugQ.data?.items ?? []).map((s) => (
                  <div key={s.id} className="rounded-md border bg-muted/40 p-3 text-sm">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="font-medium">{s.title}</p>
                        {s.url ? (
                          <a className="text-primary underline-offset-4 hover:underline" href={s.url} target="_blank" rel="noreferrer">
                            Open posting
                          </a>
                        ) : null}
                        <p className="mt-1 line-clamp-3 text-muted-foreground">{s.description}</p>
                        {s.relevance_score != null ? (
                          <p className="mt-1 text-xs text-muted-foreground">Relevance {s.relevance_score}</p>
                        ) : null}
                      </div>
                      <div className="flex gap-2">
                        <Button type="button" size="sm" disabled={patchSug.isPending} onClick={() => void patchSug.mutateAsync({ id: s.id, status: "accepted" })}>
                          Accept
                        </Button>
                        <Button type="button" size="sm" variant="outline" disabled={patchSug.isPending} onClick={() => void patchSug.mutateAsync({ id: s.id, status: "dismissed" })}>
                          Dismiss
                        </Button>
                      </div>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Add job (manual)</CardTitle>
          <CardDescription>Copy JD when URL import is not available.</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="space-y-3" onSubmit={onCreate}>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-2">
                <Label>Title</Label>
                <Input value={title} onChange={(e) => setTitle(e.target.value)} required />
              </div>
              <div className="space-y-2">
                <Label>Company</Label>
                <Input value={company} onChange={(e) => setCompany(e.target.value)} />
              </div>
            </div>
            <div className="space-y-2">
              <Label>Description</Label>
              <Textarea rows={8} value={desc} onChange={(e) => setDesc(e.target.value)} required />
            </div>
            {err && <p className="text-sm text-destructive">{err}</p>}
            <Button type="submit" disabled={createMut.isPending}>
              {createMut.isPending ? "Saving..." : "Save job"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex flex-wrap items-center gap-2">
            Jobs <Badge variant="secondary">{(jobsQ.data?.items ?? []).length}</Badge>
          </CardTitle>
          <CardDescription>Filter and sort your pipeline.</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <div className="space-y-2">
            <Label className="text-xs">Status</Label>
            <select
              className="flex h-10 rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              value={filters.pipeline_status ?? ""}
              onChange={(e) =>
                setFilters((f) => ({
                  ...f,
                  pipeline_status: e.target.value || undefined,
                }))
              }
            >
              {statusFilterOptions.map((s) => (
                <option key={s || "all"} value={s}>
                  {s === "" ? "All statuses" : s}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-2">
            <Label className="text-xs">Sort</Label>
            <select
              className="flex h-10 rounded-md border border-input bg-background px-3 py-2 text-sm"
              value={filters.sort ?? "created_at"}
              onChange={(e) =>
                setFilters((f) => ({
                  ...f,
                  sort: e.target.value as JobsListFilters["sort"],
                }))
              }
            >
              <option value="created_at">Created</option>
              <option value="applied_at">Applied</option>
              <option value="updated_at">Updated</option>
            </select>
          </div>
          <div className="space-y-2">
            <Label className="text-xs">Order</Label>
            <select
              className="flex h-10 rounded-md border border-input bg-background px-3 py-2 text-sm"
              value={filters.order ?? "desc"}
              onChange={(e) =>
                setFilters((f) => ({
                  ...f,
                  order: e.target.value as JobsListFilters["order"],
                }))
              }
            >
              <option value="desc">Newest first</option>
              <option value="asc">Oldest first</option>
            </select>
          </div>
          <div className="space-y-2">
            <Label className="text-xs">View</Label>
            <select
              className="flex h-10 rounded-md border border-input bg-background px-3 py-2 text-sm"
              value={viewMode}
              onChange={(e) => setViewMode(e.target.value as "list" | "kanban")}
            >
              <option value="list">List</option>
              <option value="kanban">Kanban</option>
            </select>
          </div>
        </CardContent>
      </Card>

      {viewMode === "list" ? (
        <div className="space-y-3">
          {(jobsQ.data?.items ?? []).map((j) => (
            <JobPipelineCard key={j.id} job={j} />
          ))}
        </div>
      ) : (
        <div className="grid gap-3 lg:grid-cols-3">
          {["discovered", "matched", "applied", "interview", "offer", "rejected"].map((stage) => {
            const items = (jobsQ.data?.items ?? []).filter((x) => x.pipeline_status === stage);
            return (
              <div key={stage} className="space-y-2 rounded-md border bg-muted/20 p-2">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium capitalize">{stage}</p>
                  <Badge variant="outline">{items.length}</Badge>
                </div>
                <div className="space-y-2">
                  {items.map((j) => (
                    <JobPipelineCard key={j.id} job={j} />
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
