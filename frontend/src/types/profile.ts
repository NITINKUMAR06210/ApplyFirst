export type ExperienceEntry = {
  title: string;
  company?: string | null;
  location?: string | null;
  start_date?: string | null;
  end_date?: string | null;
  bullets: string[];
};

export type EducationEntry = {
  degree?: string | null;
  institution?: string | null;
  year?: string | null;
  details?: string | null;
};

export type ProjectEntry = {
  name: string;
  description?: string | null;
  tech_stack: string[];
};

export type ProfileStructured = {
  summary?: string | null;
  skills: string[];
  experience: ExperienceEntry[];
  education: EducationEntry[];
  projects: ProjectEntry[];
};

export type ResumeHistoryItem = {
  id: string;
  original_filename: string;
  mime_type?: string | null;
  created_at: string;
};

export type ProfileResponse = {
  parsing_status: string;
  parsing_error?: string | null;
  confidence_preview?: string | null;
  original_filename?: string | null;
  mime_type?: string | null;
  has_resume_file: boolean;
  structured?: ProfileStructured | null;
  raw_extracted_preview?: string | null;
  raw_extracted_total_chars: number;
  raw_extracted_total_lines: number;
  resume_history: ResumeHistoryItem[];
};

export function emptyStructured(): ProfileStructured {
  return {
    summary: "",
    skills: [],
    experience: [],
    education: [],
    projects: [],
  };
}
