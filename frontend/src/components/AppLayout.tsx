import { Link, Outlet } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { useLogout } from "@/hooks/useAuth";
import { useAuthStore } from "@/stores/authStore";

export function AppLayout() {
  const token = useAuthStore((s) => s.token);
  const logout = useLogout();

  return (
    <div className="min-h-screen flex flex-col">
      <header className="border-b bg-card">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3">
          <Link to="/" className="font-semibold tracking-tight">
            ApplyFirst
          </Link>
          <nav className="flex flex-wrap items-center gap-2 text-sm">
            <Button variant="ghost" asChild>
              <Link to="/">Home</Link>
            </Button>
            {token ? (
              <>
                <Button variant="ghost" asChild>
                  <Link to="/dashboard">Dashboard</Link>
                </Button>
                <Button variant="ghost" asChild>
                  <Link to="/profile">Profile</Link>
                </Button>
                <Button variant="ghost" asChild>
                  <Link to="/matching">Matching</Link>
                </Button>
                <Button variant="ghost" asChild>
                  <Link to="/pipeline">Pipeline</Link>
                </Button>
                <Button variant="ghost" asChild>
                  <Link to="/monitoring">Monitoring</Link>
                </Button>
                <Button variant="ghost" asChild>
                  <Link to="/qa-test">QA</Link>
                </Button>
                <Button variant="ghost" asChild>
                  <Link to="/settings/llm">LLM settings</Link>
                </Button>
                <Button variant="outline" onClick={logout}>
                  Log out
                </Button>
              </>
            ) : (
              <>
                <Button variant="ghost" asChild>
                  <Link to="/login">Log in</Link>
                </Button>
                <Button asChild>
                  <Link to="/register">Register</Link>
                </Button>
              </>
            )}
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8">
        <Outlet />
      </main>
    </div>
  );
}
