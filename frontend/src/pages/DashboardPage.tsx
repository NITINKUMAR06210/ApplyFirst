import { Navigate } from "react-router-dom";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useJobsQuery } from "@/hooks/useJobs";
import { useMatchingRecordsQuery } from "@/hooks/useMatching";
import { useMonitoringAnalyticsQuery, useMonitoringSummaryQuery } from "@/hooks/useMonitoring";
import { useAuthStore } from "@/stores/authStore";

function pct(v: number) {
  return `${(v * 100).toFixed(1)}%`;
}

export function DashboardPage() {
  const token = useAuthStore((s) => s.token);
  const jobsQ = useJobsQuery();
  const recordsQ = useMatchingRecordsQuery();
  const analyticsQ = useMonitoringAnalyticsQuery();
  const summaryQ = useMonitoringSummaryQuery();

  if (!token) return <Navigate to="/login" replace />;

  const jobs = jobsQ.data?.items ?? [];
  const totalJobs = jobs.length;
  const byStatus = jobs.reduce<Record<string, number>>((acc, j) => {
    acc[j.pipeline_status] = (acc[j.pipeline_status] || 0) + 1;
    return acc;
  }, {});

  const records = recordsQ.data ?? [];
  const avgScore = records.length ? records.reduce((sum, r) => sum + r.overall_score, 0) / records.length : 0;
  const responseRate =
    totalJobs > 0 ? ((byStatus.interview || 0) + (byStatus.offer || 0) + (byStatus.rejected || 0)) / totalJobs : 0;

  const profileCompleteness = (() => {
    const statuses = ["discovered", "matched", "applied", "interview", "offer", "rejected"];
    const present = statuses.filter((s) => (byStatus[s] || 0) > 0).length;
    return present / statuses.length;
  })();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">Dashboard</h1>
        <p className="mt-2 text-muted-foreground">Pipeline visibility, confidence trends, and response signal health.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardHeader>
            <CardTitle>Total applications tracked</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold">{totalJobs}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Average confidence</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold">{pct(avgScore)}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Response rate</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold">{pct(responseRate)}</p>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Pipeline coverage</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-3xl font-semibold">{pct(profileCompleteness)}</p>
            <p className="text-xs text-muted-foreground">Profile completeness style proxy for stage diversity</p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Applications by stage</CardTitle>
          <CardDescription>Quick visual pipeline balance.</CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {Object.entries(byStatus).length === 0 ? (
            <p className="text-sm text-muted-foreground">No jobs yet.</p>
          ) : (
            Object.entries(byStatus).map(([stage, count]) => {
              const width = totalJobs ? Math.max(6, Math.round((count / totalJobs) * 100)) : 0;
              return (
                <div key={stage}>
                  <div className="mb-1 flex items-center justify-between text-sm">
                    <span>{stage}</span>
                    <span>{count}</span>
                  </div>
                  <div className="h-2 rounded bg-muted">
                    <div className="h-2 rounded bg-primary" style={{ width: `${width}%` }} />
                  </div>
                </div>
              );
            })
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Monitoring footprint</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2 text-sm sm:grid-cols-2">
          <p>Email messages: {analyticsQ.data?.email_messages_total ?? "—"}</p>
          <p>Linked messages: {analyticsQ.data?.email_messages_linked ?? "—"}</p>
          <p>Monitoring events: {summaryQ.data?.total_events ?? "—"}</p>
          <p>Events linked to jobs: {summaryQ.data?.linked_to_jobs ?? "—"}</p>
        </CardContent>
      </Card>
    </div>
  );
}
