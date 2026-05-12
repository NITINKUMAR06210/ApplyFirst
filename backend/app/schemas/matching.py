from __future__ import annotations

from pydantic import BaseModel, Field


class MatchingRequest(BaseModel):
    job_title: str | None = None
    job_description: str = Field(min_length=30)
    use_llm: bool = False


class MatchingBreakdown(BaseModel):
    semantic_similarity: float
    keyword_overlap: float
    experience_alignment: float
    profile_completeness: float


class MatchingResponse(BaseModel):
    overall_score: float
    breakdown: MatchingBreakdown
    matched_keywords: list[str]
    missing_keywords: list[str]
    explanation: str
    strengths: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)
    llm_note: str | None = None
    llm_note_error: str | None = Field(
        default=None,
        description="Populated when use_llm was true but the advisory LLM call could not complete.",
    )


class MatchManyRequest(BaseModel):
    job_ids: list[str] = Field(min_length=1)
    use_llm: bool = False


class MatchRecordOut(BaseModel):
    id: str
    job_posting_id: str
    overall_score: float
    explanation: str
    created_at: str


class MatchingFeedbackIn(BaseModel):
    verdict: str = Field(pattern="^(right|wrong)$")
    overall_score: float = Field(ge=0.0, le=1.0)
    job_posting_id: str | None = None
    job_title: str | None = Field(default=None, max_length=300)
    notes: str | None = None


class MatchingFeedbackOut(BaseModel):
    id: str
    verdict: str
    overall_score: float
    job_posting_id: str | None = None
    job_title: str | None = None
    notes: str | None = None
    created_at: str
