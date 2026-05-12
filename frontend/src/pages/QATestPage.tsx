import { useState } from "react";
import { Navigate } from "react-router-dom";

import { apiFetch } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuthStore } from "@/stores/authStore";

type CheckResult = { name: string; passed: boolean; detail: string };

export function QATestPage() {
  const token = useAuthStore((s) => s.token);
  const [running, setRunning] = useState(false);
  const [results, setResults] = useState<CheckResult[]>([]);

  if (!token) return <Navigate to="/login" replace />;

  async function runChecks() {
    setRunning(true);
    const out: CheckResult[] = [];
    try {
      const me = await apiFetch<{ email: string }>("/auth/me", { token });
      out.push({ name: "Auth /me", passed: true, detail: me.email });
    } catch (e) {
      out.push({ name: "Auth /me", passed: false, detail: String(e) });
    }

    try {
      const refreshed = await apiFetch<{ access_token: string }>("/auth/refresh", {
        method: "POST",
        token,
      });
      out.push({
        name: "Auth refresh",
        passed: typeof refreshed.access_token === "string" && refreshed.access_token.length > 10,
        detail: "refresh endpoint returned token",
      });
    } catch (e) {
      out.push({ name: "Auth refresh", passed: false, detail: String(e) });
    }

    try {
      const profile = await apiFetch<{ parsing_status: string; structured: unknown }>("/profile", { token });
      out.push({
        name: "Profile available",
        passed: Boolean(profile.structured),
        detail: `status=${profile.parsing_status}`,
      });
    } catch (e) {
      out.push({ name: "Profile available", passed: false, detail: String(e) });
    }

    try {
      const jobs = await apiFetch<{ items: unknown[] }>("/jobs", { token });
      out.push({ name: "Jobs list", passed: true, detail: `count=${jobs.items.length}` });
    } catch (e) {
      out.push({ name: "Jobs list", passed: false, detail: String(e) });
    }

    try {
      const jd =
        "Need full stack engineer with React TypeScript SQL REST APIs, shipping features and collaborating across teams.";
      const score = await apiFetch<{ overall_score: number }>("/matching/score", {
        method: "POST",
        token,
        body: JSON.stringify({ job_title: "Full Stack Engineer", job_description: jd, use_llm: false }),
      });
      out.push({ name: "Matching score", passed: score.overall_score >= 0, detail: `score=${score.overall_score}` });
    } catch (e) {
      out.push({ name: "Matching score", passed: false, detail: String(e) });
    }

    try {
      const fb = await apiFetch<{ id: string }>("/matching/feedback", {
        method: "POST",
        token,
        body: JSON.stringify({
          verdict: "right",
          overall_score: 0.75,
          job_title: "QA Full Stack Role",
          notes: "Smoke feedback write",
        }),
      });
      out.push({ name: "Matching feedback write", passed: Boolean(fb.id), detail: fb.id ? "ok" : "missing id" });
    } catch (e) {
      out.push({ name: "Matching feedback write", passed: false, detail: String(e) });
    }

    setResults(out);
    setRunning(false);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">QA Test Mode</h1>
        <p className="mt-2 text-muted-foreground">Run sequential smoke checks and view pass/fail results quickly.</p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Run checks</CardTitle>
          <CardDescription>Auth, profile, jobs, and matching flow checks.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Button onClick={() => void runChecks()} disabled={running}>
            {running ? "Running..." : "Run QA checks"}
          </Button>
          <div className="space-y-2">
            {results.map((r) => (
              <div key={r.name} className="rounded-md border p-3 text-sm">
                <div className="flex items-center gap-2">
                  <span className="font-medium">{r.name}</span>
                  <Badge variant={r.passed ? "default" : "destructive"}>{r.passed ? "PASS" : "FAIL"}</Badge>
                </div>
                <p className="mt-1 text-muted-foreground">{r.detail}</p>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
