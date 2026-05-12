import { FormEvent, useState } from "react";
import { Navigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useJobsQuery } from "@/hooks/useJobs";
import { useCompareMultipleMutation, useMatchingFeedbackMutation, useMatchScoreMutation } from "@/hooks/useMatching";
import { useAuthStore } from "@/stores/authStore";

function pct(v: number) {
  return `${(v * 100).toFixed(1)}%`;
}

export function MatchingPage() {
  const token = useAuthStore((s) => s.token);
  const matchMut = useMatchScoreMutation();
  const compareMut = useCompareMultipleMutation();
  const feedbackMut = useMatchingFeedbackMutation();
  const jobsQ = useJobsQuery();
  const [jobTitle, setJobTitle] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [useLlm, setUseLlm] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [feedbackNote, setFeedbackNote] = useState("");
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  if (!token) return <Navigate to="/login" replace />;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await matchMut.mutateAsync({
        job_title: jobTitle.trim() || null,
        job_description: jobDescription,
        use_llm: useLlm,
      });
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Matching failed");
    }
  }

  const result = matchMut.data;
  const compareResults = compareMut.data ?? [];

  async function onFeedback(verdict: "right" | "wrong") {
    if (!result) return;
    setFeedbackMsg(null);
    try {
      await feedbackMut.mutateAsync({
        verdict,
        overall_score: result.overall_score,
        job_title: jobTitle.trim() || null,
        notes: feedbackNote.trim() || null,
      });
      setFeedbackMsg("Feedback saved.");
      setFeedbackNote("");
    } catch (err) {
      setFeedbackMsg(err instanceof ApiError ? err.detail : "Could not save feedback");
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">Resume ↔ Job matching</h1>
        <p className="mt-2 text-muted-foreground">
          Local matching is always used (embeddings + keyword overlap + experience fit). LLM is optional for a concise
          advisory note.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Paste job description</CardTitle>
          <CardDescription>Requires an uploaded and parsed profile first.</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={onSubmit}>
            <div className="space-y-2">
              <Label htmlFor="jobTitle">Job title (optional)</Label>
              <Input id="jobTitle" value={jobTitle} onChange={(e) => setJobTitle(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="jd">Job description</Label>
              <Textarea
                id="jd"
                rows={14}
                value={jobDescription}
                onChange={(e) => setJobDescription(e.target.value)}
                placeholder="Paste full JD here..."
                required
              />
            </div>
            <label className="inline-flex items-center gap-2 text-sm">
              <input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} />
              Use LLM for optional fit advice (local score still primary)
            </label>
            {error && <p className="text-sm text-destructive">{error}</p>}
            <Button type="submit" disabled={matchMut.isPending || jobDescription.trim().length < 30}>
              {matchMut.isPending ? "Scoring..." : "Score match"}
            </Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Compare saved jobs</CardTitle>
          <CardDescription>Select multiple saved JDs and rank them against your profile.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="max-h-48 space-y-2 overflow-auto rounded-md border p-3">
            {(jobsQ.data?.items ?? []).map((j) => (
              <label key={j.id} className="flex items-start gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={selected.includes(j.id)}
                  onChange={(e) =>
                    setSelected((prev) => (e.target.checked ? [...prev, j.id] : prev.filter((x) => x !== j.id)))
                  }
                />
                <span>
                  <span className="font-medium">{j.title}</span>
                  {j.company ? ` · ${j.company}` : ""}
                </span>
              </label>
            ))}
          </div>
          <Button
            type="button"
            variant="outline"
            disabled={compareMut.isPending || selected.length === 0}
            onClick={() => void compareMut.mutateAsync({ job_ids: selected, use_llm: useLlm })}
          >
            {compareMut.isPending ? "Comparing..." : "Compare selected"}
          </Button>
          {compareResults.length > 0 && (
            <div className="space-y-2">
              {compareResults.map((r, idx) => (
                <div key={`${idx}-${r.overall_score}`} className="rounded-md border p-3 text-sm">
                  <div className="font-medium">Rank #{idx + 1}: {pct(r.overall_score)}</div>
                  <div className="text-muted-foreground">{r.explanation}</div>
                  {r.llm_note_error && (
                    <p className="mt-2 text-destructive text-xs">{r.llm_note_error}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {result && (
        <Card>
          <CardHeader>
            <CardTitle>
              Match score <Badge className="ml-2">{pct(result.overall_score)}</Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid gap-2 sm:grid-cols-2">
              <p>Semantic similarity: {pct(result.breakdown.semantic_similarity)}</p>
              <p>Keyword overlap: {pct(result.breakdown.keyword_overlap)}</p>
              <p>Experience alignment: {pct(result.breakdown.experience_alignment)}</p>
              <p>Profile completeness: {pct(result.breakdown.profile_completeness)}</p>
            </div>
            <p className="text-sm">{result.explanation}</p>
            {result.strengths.length > 0 && (
              <div>
                <p className="mb-1 text-sm font-medium">Strengths</p>
                <ul className="list-disc pl-5 text-sm">
                  {result.strengths.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </div>
            )}
            {result.risks.length > 0 && (
              <div>
                <p className="mb-1 text-sm font-medium">Risks</p>
                <ul className="list-disc pl-5 text-sm">
                  {result.risks.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </div>
            )}
            {result.improvement_suggestions.length > 0 && (
              <div>
                <p className="mb-1 text-sm font-medium">Suggested improvements</p>
                <ul className="list-disc pl-5 text-sm">
                  {result.improvement_suggestions.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
              </div>
            )}
            <div>
              <p className="mb-1 text-sm font-medium">Matched keywords</p>
              <div className="flex flex-wrap gap-1">
                {result.matched_keywords.map((k) => (
                  <Badge key={k} variant="outline">
                    {k}
                  </Badge>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-1 text-sm font-medium">Missing keywords</p>
              <div className="flex flex-wrap gap-1">
                {result.missing_keywords.map((k) => (
                  <Badge key={k} variant="secondary">
                    {k}
                  </Badge>
                ))}
              </div>
            </div>
            {result.llm_note_error && (
              <div className="rounded-md border border-destructive/40 bg-destructive/5 p-3 text-sm text-destructive">
                <p className="mb-1 font-medium">LLM advisory failed</p>
                {result.llm_note_error}
              </div>
            )}
            {result.llm_note && (
              <div className="rounded-md border bg-muted/40 p-3 text-sm whitespace-pre-wrap">
                <p className="mb-1 font-medium">LLM advisory note</p>
                {result.llm_note}
              </div>
            )}
            <div className="space-y-2 border-t pt-3">
              <p className="text-sm font-medium">Was this score useful?</p>
              <Textarea
                rows={3}
                value={feedbackNote}
                onChange={(e) => setFeedbackNote(e.target.value)}
                placeholder="Optional note to improve future matching quality"
              />
              <div className="flex flex-wrap gap-2">
                <Button type="button" size="sm" variant="outline" disabled={feedbackMut.isPending} onClick={() => void onFeedback("right")}>
                  Score feels right
                </Button>
                <Button type="button" size="sm" variant="outline" disabled={feedbackMut.isPending} onClick={() => void onFeedback("wrong")}>
                  Score feels wrong
                </Button>
              </div>
              {feedbackMsg ? <p className="text-xs text-muted-foreground">{feedbackMsg}</p> : null}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
