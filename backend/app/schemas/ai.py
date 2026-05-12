from __future__ import annotations

from pydantic import BaseModel, Field


class ProfileRefineRequest(BaseModel):
    target_role: str | None = None


class ResumeRewriteRequest(BaseModel):
    job_description: str = Field(min_length=30)


class TailoringAnalyzeRequest(BaseModel):
    job_description: str = Field(min_length=30)
    tailored_text: str = Field(min_length=30)


class TailoringKeywordHit(BaseModel):
    keyword: str
    job_count: int
    draft_count: int


class TailoringAnalyzeOut(BaseModel):
    ats_score: float
    matched_keywords: list[TailoringKeywordHit]
    missing_keywords: list[str]
    recommendations: list[str]


class CoverLetterRequest(BaseModel):
    job_title: str
    company: str | None = None
    job_description: str = Field(min_length=30)


class TextOut(BaseModel):
    text: str
