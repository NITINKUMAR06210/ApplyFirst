from __future__ import annotations

from pydantic import BaseModel, Field


class ExperienceEntry(BaseModel):
    title: str = ""
    company: str | None = None
    location: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    bullets: list[str] = Field(default_factory=list)


class EducationEntry(BaseModel):
    degree: str | None = None
    institution: str | None = None
    year: str | None = None
    details: str | None = None


class ProjectEntry(BaseModel):
    name: str = ""
    description: str | None = None
    tech_stack: list[str] = Field(default_factory=list)


class ProfileStructured(BaseModel):
    summary: str | None = None
    skills: list[str] = Field(default_factory=list)
    experience: list[ExperienceEntry] = Field(default_factory=list)
    education: list[EducationEntry] = Field(default_factory=list)
    projects: list[ProjectEntry] = Field(default_factory=list)


class ProfilePut(BaseModel):
    structured: ProfileStructured


class ResumeHistoryItem(BaseModel):
    id: str
    original_filename: str
    mime_type: str | None = None
    created_at: str


class ProfileResponse(BaseModel):
    parsing_status: str
    parsing_error: str | None = None
    confidence_preview: str | None = None
    original_filename: str | None = None
    mime_type: str | None = None
    has_resume_file: bool = False
    structured: ProfileStructured | None = None
    raw_extracted_preview: str | None = Field(
        default=None,
        description="First ~1200 chars of extracted text for debugging / manual cleanup.",
    )
    raw_extracted_total_chars: int = 0
    raw_extracted_total_lines: int = 0
    resume_history: list[ResumeHistoryItem] = Field(default_factory=list)
