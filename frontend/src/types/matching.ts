export type MatchingRequest = {
  job_title?: string | null;
  job_description: string;
  use_llm: boolean;
};

export type MatchingResponse = {
  overall_score: number;
  breakdown: {
    semantic_similarity: number;
    keyword_overlap: number;
    experience_alignment: number;
    profile_completeness: number;
  };
  matched_keywords: string[];
  missing_keywords: string[];
  explanation: string;
  strengths: string[];
  risks: string[];
  improvement_suggestions: string[];
  llm_note?: string | null;
  llm_note_error?: string | null;
};

export type MatchingFeedbackRequest = {
  verdict: "right" | "wrong";
  overall_score: number;
  job_posting_id?: string | null;
  job_title?: string | null;
  notes?: string | null;
};
