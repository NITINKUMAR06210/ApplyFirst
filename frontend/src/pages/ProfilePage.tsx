import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { Navigate } from "react-router-dom";

import { ApiError } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  useDeleteResumeMutation,
  useDeleteSnapshotMutation,
  useProfilePutMutation,
  useProfileQuery,
  useReparseMutation,
  useResumeUploadMutation,
} from "@/hooks/useProfile";
import { useAuthStore } from "@/stores/authStore";
import type { EducationEntry, ExperienceEntry, ProfileStructured, ProjectEntry } from "@/types/profile";
import { emptyStructured } from "@/types/profile";

function statusBadge(status: string) {
  if (status === "completed") return <Badge variant="default">Parsed</Badge>;
  if (status === "completed_local") return <Badge variant="secondary">Parsed (local)</Badge>;
  if (status === "completed_hybrid") return <Badge variant="default">Parsed (LLM optional)</Badge>;
  if (status === "parsing") return <Badge variant="secondary">Parsing…</Badge>;
  if (status === "failed") return <Badge variant="destructive">Parse failed</Badge>;
  if (status === "empty") return <Badge variant="muted">No resume yet</Badge>;
  return <Badge variant="outline">{status}</Badge>;
}

function parseSkillsBlock(raw: string): string[] {
  const parts = raw.split(/[\n,]+/).map((s) => s.trim());
  return [...new Set(parts.filter(Boolean))];
}

export function ProfilePage() {
  const token = useAuthStore((s) => s.token);
  const fileRef = useRef<HTMLInputElement>(null);
  const profileQ = useProfileQuery();
  const putMut = useProfilePutMutation();
  const uploadMut = useResumeUploadMutation();
  const reparseMut = useReparseMutation();
  const deleteResumeMut = useDeleteResumeMutation();
  const deleteSnapshotMut = useDeleteSnapshotMutation();

  const [dragOver, setDragOver] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [successToast, setSuccessToast] = useState<string | null>(null);
  const [skillsText, setSkillsText] = useState("");
  const [draft, setDraft] = useState<ProfileStructured>(() => emptyStructured());

  const profile = profileQ.data;
  const structuredKey = JSON.stringify(profile?.structured ?? null);

  useEffect(() => {
    if (!profile?.structured) {
      setDraft(emptyStructured());
      setSkillsText("");
      return;
    }
    setDraft({
      summary: profile.structured.summary ?? "",
      skills: [...profile.structured.skills],
      experience: profile.structured.experience.map((e) => ({
        ...e,
        bullets: [...e.bullets],
      })),
      education: profile.structured.education.map((e) => ({ ...e })),
      projects: profile.structured.projects.map((p) => ({
        ...p,
        tech_stack: [...p.tech_stack],
      })),
    });
    setSkillsText(profile.structured.skills.join("\n"));
  }, [structuredKey]);

  const syncSkillsFromText = useCallback((text: string) => {
    setSkillsText(text);
    setDraft((d) => ({ ...d, skills: parseSkillsBlock(text) }));
  }, []);

  async function onSave(e: FormEvent) {
    e.preventDefault();
    setSaveError(null);
    setSaveSuccess(null);
    const structured: ProfileStructured = {
      ...draft,
      skills: parseSkillsBlock(skillsText),
    };
    try {
      await putMut.mutateAsync(structured);
      setSaveSuccess("Profile saved.");
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.detail : "Could not save profile");
    }
  }

  async function onPickFile(file: File | undefined) {
    if (!file) return;
    setUploadError(null);
    setSuccessToast(null);
    try {
      await uploadMut.mutateAsync(file);
      setSuccessToast("Resume uploaded and parsed.");
    } catch (err) {
      setUploadError(err instanceof ApiError ? err.detail : "Upload failed");
    }
  }

  async function onReparse() {
    setUploadError(null);
    setSuccessToast(null);
    try {
      await reparseMut.mutateAsync();
      setSuccessToast("Resume re-parsed.");
    } catch (err) {
      setUploadError(err instanceof ApiError ? err.detail : "Re-parse failed");
    }
  }

  async function onDeleteResume() {
    setUploadError(null);
    setSuccessToast(null);
    try {
      await deleteResumeMut.mutateAsync();
      setDraft(emptyStructured());
      setSkillsText("");
      setSuccessToast("Previous resume deleted. You can upload a new file now.");
    } catch (err) {
      setUploadError(err instanceof ApiError ? err.detail : "Could not delete previous resume");
    }
  }

  async function onDeleteSnapshot(snapshotId: string) {
    setUploadError(null);
    setSuccessToast(null);
    try {
      await deleteSnapshotMut.mutateAsync(snapshotId);
      setSuccessToast("Snapshot deleted.");
    } catch (err) {
      setUploadError(err instanceof ApiError ? err.detail : "Could not delete snapshot");
    }
  }

  function updateExperience(i: number, patch: Partial<ExperienceEntry>) {
    setDraft((d) => {
      const experience = [...d.experience];
      experience[i] = { ...experience[i], ...patch };
      return { ...d, experience };
    });
  }

  function removeExperience(i: number) {
    setDraft((d) => ({ ...d, experience: d.experience.filter((_, idx) => idx !== i) }));
  }

  function addExperience() {
    setDraft((d) => ({
      ...d,
      experience: [
        ...d.experience,
        { title: "", company: "", location: "", start_date: "", end_date: "", bullets: [] },
      ],
    }));
  }

  function updateEducation(i: number, patch: Partial<EducationEntry>) {
    setDraft((d) => {
      const education = [...d.education];
      education[i] = { ...education[i], ...patch };
      return { ...d, education };
    });
  }

  function addEducation() {
    setDraft((d) => ({
      ...d,
      education: [...d.education, { degree: "", institution: "", year: "", details: "" }],
    }));
  }

  function removeEducation(i: number) {
    setDraft((d) => ({ ...d, education: d.education.filter((_, idx) => idx !== i) }));
  }

  function updateProject(i: number, patch: Partial<ProjectEntry>) {
    setDraft((d) => {
      const projects = [...d.projects];
      projects[i] = { ...projects[i], ...patch };
      return { ...d, projects };
    });
  }

  function addProject() {
    setDraft((d) => ({
      ...d,
      projects: [...d.projects, { name: "", description: "", tech_stack: [] }],
    }));
  }

  function removeProject(i: number) {
    setDraft((d) => ({ ...d, projects: d.projects.filter((_, idx) => idx !== i) }));
  }

  if (!token) return <Navigate to="/login" replace />;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">Profile & resume</h1>
          <p className="mt-2 max-w-2xl text-muted-foreground">
          Upload a PDF or DOCX resume. We extract and structure it locally (no LLM required), then let you edit before
          matching.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {profileQ.isLoading && <span className="text-sm text-muted-foreground">Loading…</span>}
          {!profileQ.isLoading && profile && statusBadge(profile.parsing_status)}
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Resume upload</CardTitle>
          <CardDescription>
            Max {Math.round((5 * 1024 * 1024) / (1024 * 1024))} MB · PDF or DOCX · Parsing runs server-side (may take a
            few seconds).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            className="hidden"
            onChange={(e) => onPickFile(e.target.files?.[0])}
          />
          <div
            role="button"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") fileRef.current?.click();
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragOver(false);
              const f = e.dataTransfer.files?.[0];
              if (f) void onPickFile(f);
            }}
            className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-10 text-center text-sm transition-colors ${
              dragOver ? "border-primary bg-muted/40" : "border-muted-foreground/25 hover:bg-muted/30"
            }`}
            onClick={() => fileRef.current?.click()}
          >
            <p className="font-medium">{uploadMut.isPending ? "Uploading & parsing…" : "Drop your resume here"}</p>
            <p className="mt-1 text-muted-foreground">or click to browse</p>
          </div>
          {profile?.original_filename && (
            <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
              <p>
                Current file: <span className="font-medium text-foreground">{profile.original_filename}</span>
              </p>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void onDeleteResume()}
                disabled={deleteResumeMut.isPending}
              >
                {deleteResumeMut.isPending ? "Deleting..." : "Delete previous file"}
              </Button>
            </div>
          )}
          {profile?.parsing_status === "failed" && (
            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" disabled={reparseMut.isPending} onClick={() => void onReparse()}>
                {reparseMut.isPending ? "Re-parsing…" : "Re-parse locally"}
              </Button>
            </div>
          )}
          {uploadError && <p className="text-sm text-destructive">{uploadError}</p>}
          {successToast && <p className="text-sm text-green-700 dark:text-green-400">{successToast}</p>}
          {profile?.parsing_error && (
            <div className="rounded-md border border-destructive/40 bg-destructive/5 p-3 text-sm">
              <p className="font-medium text-destructive">Parse error</p>
              <p className="mt-1 whitespace-pre-wrap">{profile.parsing_error}</p>
            </div>
          )}
        </CardContent>
      </Card>

      {profile?.confidence_preview && (
        <Card>
          <CardHeader>
            <CardTitle>Strengths preview</CardTitle>
            <CardDescription>Grounded summary derived from your resume text.</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-sm leading-relaxed">{profile.confidence_preview}</p>
          </CardContent>
        </Card>
      )}

      {profile?.raw_extracted_preview && (
        <Card>
          <CardHeader>
            <CardTitle>Extracted text preview</CardTitle>
            <CardDescription>
              Preview only. Full extracted text is stored server-side and used for parsing. Captured{" "}
              {profile.raw_extracted_total_chars.toLocaleString()} chars across{" "}
              {profile.raw_extracted_total_lines.toLocaleString()} non-empty lines.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-md bg-muted p-3 text-xs">
              {profile.raw_extracted_preview}
            </pre>
          </CardContent>
        </Card>
      )}

      <form className="space-y-8" onSubmit={onSave}>
        <Card>
          <CardHeader>
            <CardTitle>Summary</CardTitle>
          </CardHeader>
          <CardContent>
            <Textarea
              rows={4}
              value={draft.summary ?? ""}
              onChange={(e) => setDraft((d) => ({ ...d, summary: e.target.value }))}
              placeholder="Professional summary"
            />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Skills</CardTitle>
            <CardDescription>One skill per line (commas also work).</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <Textarea rows={6} value={skillsText} onChange={(e) => syncSkillsFromText(e.target.value)} />
            <div className="flex flex-wrap gap-1">
              {draft.skills.slice(0, 40).map((s) => (
                <Badge key={s} variant="outline">
                  {s}
                </Badge>
              ))}
              {draft.skills.length > 40 && (
                <Badge variant="muted">+{draft.skills.length - 40} more</Badge>
              )}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Experience</CardTitle>
              <CardDescription>Roles and bullet points.</CardDescription>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={addExperience}>
              Add role
            </Button>
          </CardHeader>
          <CardContent className="space-y-6">
            {draft.experience.length === 0 && (
              <p className="text-sm text-muted-foreground">No roles yet — add one or upload a resume.</p>
            )}
            {draft.experience.map((ex, i) => (
              <div key={i} className="space-y-3 rounded-lg border p-4">
                <div className="flex justify-between gap-2">
                  <p className="text-sm font-medium">Role {i + 1}</p>
                  <Button type="button" variant="ghost" size="sm" onClick={() => removeExperience(i)}>
                    Remove
                  </Button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label>Title</Label>
                    <Input value={ex.title} onChange={(e) => updateExperience(i, { title: e.target.value })} />
                  </div>
                  <div className="space-y-2">
                    <Label>Company</Label>
                    <Input
                      value={ex.company ?? ""}
                      onChange={(e) => updateExperience(i, { company: e.target.value })}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Location</Label>
                    <Input
                      value={ex.location ?? ""}
                      onChange={(e) => updateExperience(i, { location: e.target.value })}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Start</Label>
                    <Input
                      value={ex.start_date ?? ""}
                      onChange={(e) => updateExperience(i, { start_date: e.target.value })}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>End</Label>
                    <Input value={ex.end_date ?? ""} onChange={(e) => updateExperience(i, { end_date: e.target.value })} />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label>Bullets (one per line)</Label>
                  <Textarea
                    rows={5}
                    value={ex.bullets.join("\n")}
                    onChange={(e) =>
                      updateExperience(i, {
                        bullets: e.target.value
                          .split("\n")
                          .map((l) => l.trim())
                          .filter(Boolean),
                      })
                    }
                  />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Education</CardTitle>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={addEducation}>
              Add education
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            {draft.education.map((ed, i) => (
              <div key={i} className="space-y-3 rounded-lg border p-4">
                <div className="flex justify-between gap-2">
                  <p className="text-sm font-medium">Entry {i + 1}</p>
                  <Button type="button" variant="ghost" size="sm" onClick={() => removeEducation(i)}>
                    Remove
                  </Button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-2">
                    <Label>Degree</Label>
                    <Input value={ed.degree ?? ""} onChange={(e) => updateEducation(i, { degree: e.target.value })} />
                  </div>
                  <div className="space-y-2">
                    <Label>Institution</Label>
                    <Input
                      value={ed.institution ?? ""}
                      onChange={(e) => updateEducation(i, { institution: e.target.value })}
                    />
                  </div>
                  <div className="space-y-2">
                    <Label>Year</Label>
                    <Input value={ed.year ?? ""} onChange={(e) => updateEducation(i, { year: e.target.value })} />
                  </div>
                </div>
                <div className="space-y-2">
                  <Label>Details</Label>
                  <Textarea
                    rows={2}
                    value={ed.details ?? ""}
                    onChange={(e) => updateEducation(i, { details: e.target.value })}
                  />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <div>
              <CardTitle>Projects</CardTitle>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={addProject}>
              Add project
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            {draft.projects.map((pr, i) => (
              <div key={i} className="space-y-3 rounded-lg border p-4">
                <div className="flex justify-between gap-2">
                  <p className="text-sm font-medium">Project {i + 1}</p>
                  <Button type="button" variant="ghost" size="sm" onClick={() => removeProject(i)}>
                    Remove
                  </Button>
                </div>
                <div className="space-y-2">
                  <Label>Name</Label>
                  <Input value={pr.name} onChange={(e) => updateProject(i, { name: e.target.value })} />
                </div>
                <div className="space-y-2">
                  <Label>Description</Label>
                  <Textarea
                    rows={3}
                    value={pr.description ?? ""}
                    onChange={(e) => updateProject(i, { description: e.target.value })}
                  />
                </div>
                <div className="space-y-2">
                  <Label>Tech stack (comma or newline separated)</Label>
                  <Textarea
                    rows={2}
                    value={pr.tech_stack.join(", ")}
                    onChange={(e) =>
                      updateProject(i, {
                        tech_stack: e.target.value
                          .split(/[\n,]+/)
                          .map((t) => t.trim())
                          .filter(Boolean),
                      })
                    }
                  />
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        {profile?.resume_history.length ? (
          <Card>
            <CardHeader>
              <CardTitle>Recent structured snapshots</CardTitle>
              <CardDescription>From previous uploads (structured JSON only — files are not archived).</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              {profile.resume_history.map((h) => (
                <div key={h.id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border px-3 py-2">
                  <div className="min-w-0">
                    <span className="font-medium">{h.original_filename}</span>
                    <div className="text-muted-foreground">{new Date(h.created_at).toLocaleString()}</div>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={deleteSnapshotMut.isPending}
                    onClick={() => void onDeleteSnapshot(h.id)}
                  >
                    {deleteSnapshotMut.isPending ? "Deleting..." : "Delete"}
                  </Button>
                </div>
              ))}
            </CardContent>
          </Card>
        ) : null}

        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={putMut.isPending}>
            {putMut.isPending ? "Saving…" : "Save profile"}
          </Button>
          {saveError && <span className="text-sm text-destructive">{saveError}</span>}
          {saveSuccess && <span className="text-sm text-green-700 dark:text-green-400">{saveSuccess}</span>}
        </div>
      </form>
    </div>
  );
}
