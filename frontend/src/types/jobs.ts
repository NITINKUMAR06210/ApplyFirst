export type JobItem = {
  id: string;
  title: string;
  company?: string | null;
  source?: string | null;
  url?: string | null;
  description: string;
  pipeline_status: string;
  notes?: string | null;
  applied_at?: string | null;
  application_portal_url?: string | null;
  follow_up_at?: string | null;
  contact_name?: string | null;
  contact_email?: string | null;
  interview_rounds?: number;
  offer_summary?: string | null;
  assisted_apply_opt_in?: boolean;
  created_at: string;
  updated_at: string;
};

export type JobListResponse = { items: JobItem[] };
