export type FeedSource = {
  id: string;
  feed_url: string;
  label?: string | null;
  enabled: boolean;
  poll_interval_seconds?: number;
  next_scheduled_at?: string | null;
  last_fetched_at?: string | null;
  last_error?: string | null;
  created_at: string;
};

export type FeedSuggestion = {
  id: string;
  feed_source_id?: string | null;
  title: string;
  company?: string | null;
  url?: string | null;
  description: string;
  status: string;
  relevance_score?: number | null;
  created_at: string;
};

export type FeedSourceListResponse = { items: FeedSource[] };
export type FeedSuggestionListResponse = { items: FeedSuggestion[] };
