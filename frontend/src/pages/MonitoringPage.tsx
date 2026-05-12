import { FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  useCreateMonitoringEventMutation,
  useMonitoringAlertsQuery,
  useMonitoringAnalyticsQuery,
  useMonitoringEventsQuery,
  useMonitoringSummaryQuery,
} from "@/hooks/useMonitoring";
import {
  useCreateEmailConnectionMutation,
  useDeleteEmailConnectionMutation,
  useEmailConnectionsQuery,
  useEmailMessagesQuery,
  usePatchEmailMessageMutation,
} from "@/hooks/useEmailConnections";
import { useJobsQuery } from "@/hooks/useJobs";
import { useAuthStore } from "@/stores/authStore";

export function MonitoringPage() {
  const token = useAuthStore((s) => s.token);
  const summaryQ = useMonitoringSummaryQuery();
  const analyticsQ = useMonitoringAnalyticsQuery();
  const alertsQ = useMonitoringAlertsQuery();
  const eventsQ = useMonitoringEventsQuery();
  const createEv = useCreateMonitoringEventMutation();
  const jobsQ = useJobsQuery({ sort: "created_at", order: "desc" });
  const emailConnQ = useEmailConnectionsQuery();
  const emailMsgQ = useEmailMessagesQuery();
  const createImap = useCreateEmailConnectionMutation();
  const deleteImap = useDeleteEmailConnectionMutation();
  const patchMsg = usePatchEmailMessageMutation();

  const [jobId, setJobId] = useState("");
  const [channel, setChannel] = useState("manual");
  const [note, setNote] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const [imapHost, setImapHost] = useState("");
  const [imapUser, setImapUser] = useState("");
  const [imapPass, setImapPass] = useState("");
  const [imapLabel, setImapLabel] = useState("");
  const [imapErr, setImapErr] = useState<string | null>(null);

  if (!token) return <Navigate to="/login" replace />;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      await createEv.mutateAsync({
        job_posting_id: jobId.trim() || null,
        channel: channel.trim() || "manual",
        summary: note.trim(),
      });
      setNote("");
    } catch (ex) {
      setErr(ex instanceof ApiError ? ex.detail : "Could not save event");
    }
  }

  async function onImapSubmit(e: FormEvent) {
    e.preventDefault();
    setImapErr(null);
    try {
      await createImap.mutateAsync({
        imap_host: imapHost.trim(),
        username: imapUser.trim(),
        password: imapPass,
        label: imapLabel.trim() || null,
      });
      setImapHost("");
      setImapUser("");
      setImapPass("");
      setImapLabel("");
    } catch (ex) {
      setImapErr(ex instanceof ApiError ? ex.detail : "Could not save connection");
    }
  }

  const pipe = analyticsQ.data?.pipeline_by_status ?? {};
  const staleCutoffMs = 30 * 60 * 1000;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">Monitoring</h1>
        <p className="mt-2 text-muted-foreground">
          Outcomes analytics, manual events, and IMAP inbox ingestion (polled by background worker).
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Analytics</CardTitle>
          <CardDescription>Pipeline distribution and automation footprint.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="text-muted-foreground">Email messages</p>
            <p className="text-2xl font-semibold">{analyticsQ.data?.email_messages_total ?? "—"}</p>
            <p className="text-xs text-muted-foreground">Linked {analyticsQ.data?.email_messages_linked ?? "—"}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Assisted apply runs</p>
            <p className="text-2xl font-semibold">{analyticsQ.data?.assisted_apply_runs_total ?? "—"}</p>
            <p className="text-xs text-muted-foreground">Completed {analyticsQ.data?.assisted_apply_runs_completed ?? "—"}</p>
          </div>
          <div className="sm:col-span-2">
            <p className="text-muted-foreground">Jobs by pipeline status</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {Object.keys(pipe).length === 0 ? (
                <span className="text-muted-foreground">—</span>
              ) : (
                Object.entries(pipe).map(([k, v]) => (
                  <span key={k} className="rounded-full border px-2 py-0.5 text-xs">
                    {k}: {v}
                  </span>
                ))
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Summary</CardTitle>
          <CardDescription>Manual monitoring events.</CardDescription>
        </CardHeader>
        <CardContent className="flex gap-6 text-sm">
          <div>
            <p className="text-muted-foreground">Total events</p>
            <p className="text-2xl font-semibold">{summaryQ.data?.total_events ?? "—"}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Linked to jobs</p>
            <p className="text-2xl font-semibold">{summaryQ.data?.linked_to_jobs ?? "—"}</p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Provider alerts</CardTitle>
          <CardDescription>Operational signals for inbox monitoring reliability.</CardDescription>
        </CardHeader>
        <CardContent className="flex gap-6 text-sm">
          <div>
            <p className="text-muted-foreground">Stale providers</p>
            <p className="text-2xl font-semibold">{alertsQ.data?.stale_count ?? "—"}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Providers with errors</p>
            <p className="text-2xl font-semibold">{alertsQ.data?.error_count ?? "—"}</p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>IMAP inbox connection</CardTitle>
          <CardDescription>
            Credentials encrypted at rest (same SECRET_KEY as LLM keys). Worker syncs on schedule when Redis + worker are running.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form className="grid gap-3 sm:grid-cols-2" onSubmit={onImapSubmit}>
            <div className="space-y-2 sm:col-span-2">
              <Label>Label</Label>
              <Input value={imapLabel} onChange={(e) => setImapLabel(e.target.value)} placeholder="Work Gmail" />
            </div>
            <div className="space-y-2">
              <Label>IMAP host</Label>
              <Input value={imapHost} onChange={(e) => setImapHost(e.target.value)} required placeholder="imap.gmail.com" />
            </div>
            <div className="space-y-2">
              <Label>Username</Label>
              <Input value={imapUser} onChange={(e) => setImapUser(e.target.value)} required />
            </div>
            <div className="space-y-2 sm:col-span-2">
              <Label>Password / app password</Label>
              <Input type="password" value={imapPass} onChange={(e) => setImapPass(e.target.value)} required />
            </div>
            {imapErr ? <p className="text-sm text-destructive sm:col-span-2">{imapErr}</p> : null}
            <div className="sm:col-span-2">
              <Button type="submit" disabled={createImap.isPending}>
                Save connection
              </Button>
            </div>
          </form>
          <div className="mt-4 space-y-2 border-t pt-4">
            <p className="text-sm font-medium">Connections</p>
            {(emailConnQ.data?.items ?? []).length === 0 ? (
              <p className="text-sm text-muted-foreground">None configured.</p>
            ) : (
              (emailConnQ.data?.items ?? []).map((c) => (
                <div key={c.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                  <span>
                    {c.label || c.imap_host} ·{" "}
                    {c.last_error ? (
                      <span className="text-destructive">{c.last_error}</span>
                    ) : c.last_sync_at && Date.now() - new Date(c.last_sync_at).getTime() > staleCutoffMs ? (
                      <span className="text-amber-600 dark:text-amber-400">stale sync</span>
                    ) : (
                      "OK"
                    )}
                  </span>
                  <Button type="button" size="sm" variant="ghost" disabled={deleteImap.isPending} onClick={() => void deleteImap.mutateAsync(c.id)}>
                    Remove
                  </Button>
                </div>
              ))
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Recent mail (synced)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm">
          {(emailMsgQ.data?.items ?? []).length === 0 ? (
            <p className="text-muted-foreground">No messages yet.</p>
          ) : (
            (emailMsgQ.data?.items ?? []).slice(0, 25).map((m) => (
              <div key={m.id} className="rounded-md border bg-muted/30 px-3 py-2">
                <p className="font-medium">{m.subject || "(no subject)"}</p>
                <p className="text-xs text-muted-foreground">
                  {m.received_at.slice(0, 16)} · {m.from_address} · {m.link_status}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <select
                    className="h-8 rounded border bg-background px-2 text-xs"
                    value={m.job_posting_id ?? ""}
                    onChange={(e) =>
                      void patchMsg.mutateAsync({
                        id: m.id,
                        job_posting_id: e.target.value || "",
                        link_status: e.target.value ? "linked_manual" : "unlinked",
                      })
                    }
                  >
                    <option value="">No linked job</option>
                    {(jobsQ.data?.items ?? []).map((j) => (
                      <option key={j.id} value={j.id}>
                        {j.title}
                      </option>
                    ))}
                  </select>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    disabled={patchMsg.isPending}
                    onClick={() => void patchMsg.mutateAsync({ id: m.id, job_posting_id: "", link_status: "dismissed" })}
                  >
                    Dismiss
                  </Button>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Log an event</CardTitle>
        </CardHeader>
        <CardContent>
          <form className="space-y-3" onSubmit={onSubmit}>
            <div className="space-y-2">
              <Label>Related job (optional)</Label>
              <select
                className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                value={jobId}
                onChange={(e) => setJobId(e.target.value)}
              >
                <option value="">— none —</option>
                {(jobsQ.data?.items ?? []).map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.title}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-2">
              <Label>Channel</Label>
              <Input value={channel} onChange={(e) => setChannel(e.target.value)} placeholder="manual / email / linkedin" />
            </div>
            <div className="space-y-2">
              <Label>What happened</Label>
              <Textarea rows={4} value={note} onChange={(e) => setNote(e.target.value)} required placeholder="e.g. Phone screen scheduled Tuesday." />
            </div>
            {err ? <p className="text-sm text-destructive">{err}</p> : null}
            <Button type="submit" disabled={createEv.isPending}>
              Save event
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Recent events</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          {(eventsQ.data?.items ?? []).length === 0 ? (
            <p className="text-muted-foreground">No events yet.</p>
          ) : (
            (eventsQ.data?.items ?? []).map((ev) => (
              <div key={ev.id} className="rounded-md border bg-muted/30 px-3 py-2">
                <p className="font-medium">{ev.summary}</p>
                <p className="text-xs text-muted-foreground">
                  {ev.occurred_at.slice(0, 16)} · {ev.channel}
                  {ev.job_posting_id ? ` · job ${ev.job_posting_id.slice(0, 8)}…` : ""}
                </p>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
