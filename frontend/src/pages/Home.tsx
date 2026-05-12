import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useMe } from "@/hooks/useAuth";
import { useAuthStore } from "@/stores/authStore";

export function Home() {
  const token = useAuthStore((s) => s.token);
  const me = useMe();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight">Dashboard</h1>
        <p className="mt-2 text-muted-foreground">
          Upload your resume and refine your structured profile first — job matching and tailoring will build on that
          data next.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Session</CardTitle>
          <CardDescription>
            Tokens are stored in <code className="rounded bg-muted px-1 py-0.5 text-xs">sessionStorage</code> for MVP.
            Plan an upgrade to httpOnly cookies for production hardening.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {!token && (
            <div className="flex flex-wrap gap-2">
              <Button asChild>
                <Link to="/register">Create account</Link>
              </Button>
              <Button variant="outline" asChild>
                <Link to="/login">Log in</Link>
              </Button>
            </div>
          )}
          {token && me.isLoading && <p className="text-sm text-muted-foreground">Loading profile…</p>}
          {token && me.data && (
            <p className="text-sm">
              Signed in as <span className="font-medium">{me.data.email}</span>
            </p>
          )}
          {token && (
            <div className="flex flex-wrap gap-2">
              <Button asChild variant="secondary">
                <Link to="/profile">Resume & profile</Link>
              </Button>
              <Button asChild variant="secondary">
                <Link to="/matching">Run matching</Link>
              </Button>
              <Button asChild variant="secondary">
                <Link to="/pipeline">Pipeline board</Link>
              </Button>
              <Button asChild variant="outline">
                <Link to="/settings/llm">LLM API key</Link>
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
