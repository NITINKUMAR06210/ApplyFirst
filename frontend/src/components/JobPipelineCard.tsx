import { FormEvent, useEffect, useState } from "react";

import { ApiError, apiFetch } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useApplyAuditQuery, useCreateApplyAuditMutation } from "@/hooks/useApplyAudit";
import {
  useAssistedConfirmMutation,
  useAssistedDryRunMutation,
  useAssistedPolicyQuery,
  useAssistedRunsQuery,
} from "@/hooks/useAssistedApply";
import { useCreateJobMaterialMutation, useJobMaterialsQuery } from "@/hooks/useJobMaterials";
import { useUpdateJobMutation } from "@/hooks/useJobs";
import type { JobItem } from "@/types/jobs";
import { useAuthStore } from "@/stores/authStore";

const STATUSES = ["discovered", "matched", "applied", "interview", "rejected", "offer"] as const;

function toLocalDatetimeValue(iso: string | null | undefined): string {
  if (!iso) return "";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function fromLocalDatetimeValue(v: string): string | null {
  if (!v.trim()) return null;
  const d = new Date(v);
  if (Number.isNaN(d.getTime())) return null;
  return d.toISOString();
}

type Props = { job: JobItem };

type AtsAnalyzeResponse = {
  ats_score: number;
  matched_keywords: Array<{ keyword: string; job_count: number; draft_count: number }>;
  missing_keywords: string[];
  recommendations: string[];
};

function simpleLineDiff(before: string, after: string): string {
  const a = before.split(/\r?\n/);
  const b = after.split(/\r?\n/);
  const max = Math.max(a.length, b.length);
  const out: string[] = [];
  for (let i = 0; i < max; i += 1) {
    const left = a[i] ?? "";
    const right = b[i] ?? "";
    if (left === right) {
      out.push(`  ${left}`);
      continue;
    }
    if (left) out.push(`- ${left}`);
    if (right) out.push(`+ ${right}`);
  }
  return out.join("\n");
}

function keywordHeatClass(ratio: number): string {
  if (ratio >= 1) return "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/40 dark:text-emerald-100";
  if (ratio >= 0.5) return "bg-amber-100 text-amber-900 dark:bg-amber-900/40 dark:text-amber-100";
  return "bg-rose-100 text-rose-900 dark:bg-rose-900/40 dark:text-rose-100";
}

export function JobPipelineCard({ job }: Props) {
  const token = useAuthStore((s) => s.token);
  const updateMut = useUpdateJobMutation();
  const materialsQ = useJobMaterialsQuery(job.id);
  const createMat = useCreateJobMaterialMutation(job.id);
  const auditsQ = useApplyAuditQuery(job.id);
  const createAudit = useCreateApplyAuditMutation(job.id);
  const dryRunMut = useAssistedDryRunMutation(job.id);
  const confirmMut = useAssistedConfirmMutation(job.id);
  const assistedRunsQ = useAssistedRunsQuery(job.id);
  const assistedPolicyQ = useAssistedPolicyQuery(job.id);

  const [crmOpen, setCrmOpen] = useState(false);
  const [appliedAt, setAppliedAt] = useState("");
  const [portalUrl, setPortalUrl] = useState("");
  const [followUpAt, setFollowUpAt] = useState("");
  const [contactName, setContactName] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [rounds, setRounds] = useState("0");
  const [offerSummary, setOfferSummary] = useState("");
  const [assistOptIn, setAssistOptIn] = useState(false);
  const [auditAction, setAuditAction] = useState("");
  const [auditDetail, setAuditDetail] = useState("");
  const [tailorErr, setTailorErr] = useState<string | null>(null);
  const [atsResult, setAtsResult] = useState<AtsAnalyzeResponse | null>(null);
  const [atsPending, setAtsPending] = useState(false);
  const [selectedDraftId, setSelectedDraftId] = useState<string | null>(null);
  const [exportMsg, setExportMsg] = useState<string | null>(null);
  const [assistPlanJson, setAssistPlanJson] = useState<string | null>(null);
  const [assistErr, setAssistErr] = useState<string | null>(null);

  useEffect(() => {
    setAppliedAt(toLocalDatetimeValue(job.applied_at ?? undefined));
    setPortalUrl(job.application_portal_url ?? "");
    setFollowUpAt(toLocalDatetimeValue(job.follow_up_at ?? undefined));
    setContactName(job.contact_name ?? "");
    setContactEmail(job.contact_email ?? "");
    setRounds(String(job.interview_rounds ?? 0));
    setOfferSummary(job.offer_summary ?? "");
    setAssistOptIn(Boolean(job.assisted_apply_opt_in));
  }, [job]);

  async function setStatus(status: string) {
    try {
      await updateMut.mutateAsync({ id: job.id, patch: { pipeline_status: status } });
    } catch {
      /* ignore */
    }
  }

  async function saveCrm(e: FormEvent) {
    e.preventDefault();
    const ir = Number.parseInt(rounds, 10);
    try {
      await updateMut.mutateAsync({
        id: job.id,
        patch: {
          applied_at: fromLocalDatetimeValue(appliedAt),
          application_portal_url: portalUrl.trim() || null,
          follow_up_at: fromLocalDatetimeValue(followUpAt),
          contact_name: contactName.trim() || null,
          contact_email: contactEmail.trim() || null,
          interview_rounds: Number.isFinite(ir) ? ir : 0,
          offer_summary: offerSummary.trim() || null,
          assisted_apply_opt_in: assistOptIn,
        },
      });
    } catch {
      /* ignore */
    }
  }

  async function generateResumeDraft() {
    if (!token) return;
    setTailorErr(null);
    try {
      const res = await apiFetch<{ text: string }>("/ai/resume-rewrite", {
        method: "POST",
        token,
        body: JSON.stringify({ job_description: job.description }),
      });
      await createMat.mutateAsync({ kind: "resume_rewrite", content: res.text });
      setAtsResult(null);
    } catch (e) {
      setTailorErr(e instanceof ApiError ? e.detail : "Could not generate resume draft");
    }
  }

  async function generateCoverLetter() {
    if (!token) return;
    setTailorErr(null);
    try {
      const res = await apiFetch<{ text: string }>("/ai/cover-letter", {
        method: "POST",
        token,
        body: JSON.stringify({
          job_title: job.title,
          company: job.company ?? null,
          job_description: job.description,
        }),
      });
      await createMat.mutateAsync({ kind: "cover_letter", content: res.text });
    } catch (e) {
      setTailorErr(e instanceof ApiError ? e.detail : "Could not generate cover letter");
    }
  }

  const resumeDrafts = (materialsQ.data?.items ?? []).filter((x) => x.kind === "resume_rewrite");
  const selectedDraft = resumeDrafts.find((x) => x.id === selectedDraftId) ?? resumeDrafts[0] ?? null;
  const previousDraft =
    selectedDraft && resumeDrafts.length > 1
      ? resumeDrafts.find((x) => x.id !== selectedDraft.id) ?? null
      : null;

  async function analyzeAtsDraft() {
    if (!token || !selectedDraft) return;
    setTailorErr(null);
    setAtsPending(true);
    try {
      const out = await apiFetch<AtsAnalyzeResponse>("/ai/tailoring-analyze", {
        method: "POST",
        token,
        body: JSON.stringify({ job_description: job.description, tailored_text: selectedDraft.content }),
      });
      setAtsResult(out);
    } catch (e) {
      setTailorErr(e instanceof ApiError ? e.detail : "Could not run ATS analysis");
    } finally {
      setAtsPending(false);
    }
  }

  function buildExportText(): string | null {
    if (!selectedDraft) return null;
    const coverLetter = (materialsQ.data?.items ?? []).find((x) => x.kind === "cover_letter");
    const lines = [
      `ApplyFirst Export`,
      `Job Title: ${job.title}`,
      `Company: ${job.company ?? "N/A"}`,
      `Source URL: ${job.url ?? "N/A"}`,
      `Pipeline Status: ${job.pipeline_status}`,
      "",
      "=== Tailored Resume Draft ===",
      selectedDraft.content,
      "",
      coverLetter ? "=== Cover Letter Draft ===" : "",
      coverLetter ? coverLetter.content : "",
      "",
      atsResult ? `ATS Score: ${(atsResult.ats_score * 100).toFixed(1)}%` : "",
      atsResult?.missing_keywords?.length ? `Missing Keywords: ${atsResult.missing_keywords.join(", ")}` : "",
    ].filter(Boolean);
    return lines.join("\n");
  }

  async function copyExportText() {
    const text = buildExportText();
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setExportMsg("Copied export text.");
    } catch {
      setExportMsg("Copy failed in this browser context.");
    }
  }

  function downloadExportText() {
    const text = buildExportText();
    if (!text) return;
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${job.title.replace(/[^a-z0-9_-]+/gi, "_").slice(0, 64)}_applyfirst_export.txt`;
    a.click();
    URL.revokeObjectURL(url);
    setExportMsg("Downloaded .txt export.");
  }

  async function onAuditSubmit(e: FormEvent) {
    e.preventDefault();
    if (!auditAction.trim()) return;
    let detail: Record<string, unknown> | null = null;
    if (auditDetail.trim()) {
      try {
        detail = JSON.parse(auditDetail) as Record<string, unknown>;
      } catch {
        detail = { note: auditDetail };
      }
    }
    try {
      await createAudit.mutateAsync({ action: auditAction.trim(), detail });
      setAuditAction("");
      setAuditDetail("");
    } catch {
      /* ignore */
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2 text-lg">
          {job.title} {job.company ? `· ${job.company}` : ""}
          <Badge variant="outline">{job.pipeline_status}</Badge>
          {job.url ? (
            <a className="text-sm font-normal text-primary underline-offset-4 hover:underline" href={job.url} target="_blank" rel="noreferrer">
              Link
            </a>
          ) : null}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm text-muted-foreground line-clamp-4">{job.description}</p>

        <div className="flex flex-wrap gap-2">
          {STATUSES.map((s) => (
            <Button key={s} type="button" size="sm" variant={job.pipeline_status === s ? "default" : "outline"} onClick={() => void setStatus(s)}>
              {s}
            </Button>
          ))}
        </div>

        <div className="space-y-2 border-t pt-4">
          <Button type="button" variant="outline" size="sm" onClick={() => setCrmOpen(!crmOpen)}>
            {crmOpen ? "Hide" : "Show"} CRM fields & tailoring
          </Button>

          {crmOpen ? (
            <div className="space-y-4 rounded-md border bg-muted/30 p-4">
              <form className="grid gap-3 sm:grid-cols-2" onSubmit={saveCrm}>
                <div className="space-y-2">
                  <Label>Applied at</Label>
                  <Input type="datetime-local" value={appliedAt} onChange={(e) => setAppliedAt(e.target.value)} />
                </div>
                <div className="space-y-2">
                  <Label>Follow-up at</Label>
                  <Input type="datetime-local" value={followUpAt} onChange={(e) => setFollowUpAt(e.target.value)} />
                </div>
                <div className="space-y-2 sm:col-span-2">
                  <Label>Application portal URL</Label>
                  <Input value={portalUrl} onChange={(e) => setPortalUrl(e.target.value)} placeholder="https://..." />
                </div>
                <div className="space-y-2">
                  <Label>Contact name</Label>
                  <Input value={contactName} onChange={(e) => setContactName(e.target.value)} />
                </div>
                <div className="space-y-2">
                  <Label>Contact email</Label>
                  <Input value={contactEmail} onChange={(e) => setContactEmail(e.target.value)} />
                </div>
                <div className="space-y-2">
                  <Label>Interview rounds</Label>
                  <Input type="number" min={0} max={99} value={rounds} onChange={(e) => setRounds(e.target.value)} />
                </div>
                <div className="flex items-center gap-2 pt-6">
                  <input
                    id={`assist-${job.id}`}
                    type="checkbox"
                    checked={assistOptIn}
                    onChange={(e) => setAssistOptIn(e.target.checked)}
                  />
                  <Label htmlFor={`assist-${job.id}`} className="font-normal">
                    Assisted-apply opt-in (Stage F audit trail)
                  </Label>
                </div>
                <div className="space-y-2 sm:col-span-2">
                  <Label>Offer summary</Label>
                  <Textarea rows={3} value={offerSummary} onChange={(e) => setOfferSummary(e.target.value)} />
                </div>
                <div className="sm:col-span-2">
                  <Button type="submit" size="sm" disabled={updateMut.isPending}>
                    Save CRM fields
                  </Button>
                </div>
              </form>

              <div className="space-y-2 border-t pt-3">
                <p className="text-sm font-medium">Tailoring (requires LLM settings)</p>
                <div className="flex flex-wrap gap-2">
                  <Button type="button" size="sm" variant="secondary" disabled={createMat.isPending} onClick={() => void generateResumeDraft()}>
                    Draft tailored resume
                  </Button>
                  <Button type="button" size="sm" variant="secondary" disabled={createMat.isPending} onClick={() => void generateCoverLetter()}>
                    Draft cover letter
                  </Button>
                </div>
                {tailorErr ? <p className="text-sm text-destructive">{tailorErr}</p> : null}
                <div className="space-y-2">
                  <p className="text-xs text-muted-foreground">Saved drafts</p>
                  <ul className="max-h-40 space-y-2 overflow-y-auto text-xs">
                    {(materialsQ.data?.items ?? []).map((m) => (
                      <li key={m.id} className="rounded border bg-background p-2">
                        <span className="font-medium">{m.kind}</span> · {new Date(m.created_at).toLocaleString()}
                        <pre className="mt-1 max-h-24 overflow-auto whitespace-pre-wrap text-[11px]">{m.content}</pre>
                      </li>
                    ))}
                  </ul>
                </div>
                {resumeDrafts.length > 0 ? (
                  <div className="space-y-2 rounded border bg-background p-2">
                    <p className="text-xs font-medium">ATS check (for tailored resume drafts)</p>
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        className="h-8 rounded border bg-background px-2 text-xs"
                        value={selectedDraft?.id ?? ""}
                        onChange={(e) => {
                          setSelectedDraftId(e.target.value);
                          setAtsResult(null);
                        }}
                      >
                        {resumeDrafts.map((d) => (
                          <option key={d.id} value={d.id}>
                            {new Date(d.created_at).toLocaleString()}
                          </option>
                        ))}
                      </select>
                      <Button type="button" size="sm" variant="outline" disabled={atsPending} onClick={() => void analyzeAtsDraft()}>
                        {atsPending ? "Analyzing..." : "Run ATS analysis"}
                      </Button>
                    </div>
                    {atsResult ? (
                      <div className="space-y-2 text-xs">
                        <p className="font-medium">ATS score: {(atsResult.ats_score * 100).toFixed(1)}%</p>
                        {atsResult.matched_keywords.length ? (
                          <div className="flex flex-wrap gap-1">
                            {atsResult.matched_keywords.slice(0, 12).map((h) => {
                              const ratio = h.job_count > 0 ? h.draft_count / h.job_count : 0;
                              return (
                                <span key={h.keyword} className={`rounded px-2 py-0.5 ${keywordHeatClass(ratio)}`}>
                                  {h.keyword} ({h.draft_count}/{h.job_count})
                                </span>
                              );
                            })}
                          </div>
                        ) : null}
                        {atsResult.missing_keywords.length ? (
                          <p>Missing keywords: {atsResult.missing_keywords.slice(0, 8).join(", ")}</p>
                        ) : (
                          <p>No major keyword gaps detected.</p>
                        )}
                        {atsResult.recommendations.map((x) => (
                          <p key={x}>- {x}</p>
                        ))}
                      </div>
                    ) : null}
                    {selectedDraft && previousDraft ? (
                      <details>
                        <summary className="cursor-pointer text-xs font-medium">Diff vs previous resume draft</summary>
                        <pre className="mt-2 max-h-52 overflow-auto whitespace-pre-wrap rounded border bg-muted/40 p-2 text-[11px]">
                          {simpleLineDiff(previousDraft.content, selectedDraft.content)}
                        </pre>
                      </details>
                    ) : null}
                    {selectedDraft ? (
                      <div className="space-y-2 border-t pt-2">
                        <p className="text-xs font-medium">Export-ready output</p>
                        <div className="flex flex-wrap gap-2">
                          <Button type="button" size="sm" variant="outline" onClick={() => void copyExportText()}>
                            Copy export text
                          </Button>
                          <Button type="button" size="sm" variant="outline" onClick={() => downloadExportText()}>
                            Download .txt
                          </Button>
                        </div>
                        {exportMsg ? <p className="text-[11px] text-muted-foreground">{exportMsg}</p> : null}
                      </div>
                    ) : null}
                  </div>
                ) : null}
              </div>

              <div className="space-y-2 border-t pt-3">
                <p className="text-sm font-medium">Apply audit log</p>
                <form className="flex flex-col gap-2 sm:flex-row sm:items-end" onSubmit={onAuditSubmit}>
                  <div className="flex-1 space-y-1">
                    <Label className="text-xs">Action</Label>
                    <Input value={auditAction} onChange={(e) => setAuditAction(e.target.value)} placeholder="e.g. form_submitted" />
                  </div>
                  <div className="flex-[2] space-y-1">
                    <Label className="text-xs">Detail (optional JSON)</Label>
                    <Input value={auditDetail} onChange={(e) => setAuditDetail(e.target.value)} placeholder='{"portal":"greenhouse"}' />
                  </div>
                  <Button type="submit" size="sm" disabled={createAudit.isPending}>
                    Log
                  </Button>
                </form>
                <ul className="text-xs text-muted-foreground">
                  {(auditsQ.data?.items ?? []).map((a) => (
                    <li key={a.id}>
                      {a.created_at.slice(0, 16)} — {a.action}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="space-y-2 border-t pt-3">
                <p className="text-sm font-medium">Assisted apply (worker queue)</p>
                <p className="text-xs text-muted-foreground">Requires opt-in above. Dry-run stores a plan; confirm enqueues execution (stub without Playwright).</p>
                {assistedPolicyQ.data ? (
                  <div className="rounded border bg-background p-2 text-xs">
                    <p>
                      Domain policy:{" "}
                      {assistedPolicyQ.data.domain_allowed ? "allowed" : "blocked"}
                      {assistedPolicyQ.data.target_domain ? ` (${assistedPolicyQ.data.target_domain})` : ""}
                    </p>
                    <p>
                      Weekly usage: {assistedPolicyQ.data.weekly_used}/{assistedPolicyQ.data.weekly_limit}
                    </p>
                    <p>
                      Score gate: latest {assistedPolicyQ.data.latest_job_score ?? "n/a"} / minimum{" "}
                      {assistedPolicyQ.data.min_job_score}
                    </p>
                  </div>
                ) : null}
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={!assistOptIn || dryRunMut.isPending}
                    onClick={async () => {
                      setAssistErr(null);
                      try {
                        const r = await dryRunMut.mutateAsync();
                        setAssistPlanJson(JSON.stringify(r.plan, null, 2));
                      } catch (e) {
                        setAssistErr(e instanceof ApiError ? e.detail : "Dry-run failed");
                      }
                    }}
                  >
                    Dry-run plan
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    disabled={!assistOptIn || confirmMut.isPending}
                    onClick={async () => {
                      setAssistErr(null);
                      try {
                        const key =
                          globalThis.crypto && "randomUUID" in globalThis.crypto
                            ? globalThis.crypto.randomUUID()
                            : `idem-${Date.now()}`;
                        await confirmMut.mutateAsync({ idempotency_key: key, consent_acknowledged: true });
                      } catch (e) {
                        setAssistErr(e instanceof ApiError ? e.detail : "Confirm failed");
                      }
                    }}
                  >
                    Queue execution
                  </Button>
                </div>
                {assistErr ? <p className="text-sm text-destructive">{assistErr}</p> : null}
                {assistPlanJson ? (
                  <pre className="max-h-48 overflow-auto rounded border bg-background p-2 text-[11px]">{assistPlanJson}</pre>
                ) : null}
                <ul className="text-xs text-muted-foreground">
                  {(assistedRunsQ.data?.items ?? []).slice(0, 5).map((r) => (
                    <li key={r.id}>
                      {r.created_at.slice(0, 16)} — {r.status}
                      {r.error ? ` · ${r.error.slice(0, 80)}` : ""}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}
