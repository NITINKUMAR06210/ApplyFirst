export type TokenResponse = {
  access_token: string;
  token_type: string;
};

export type UserPublic = {
  id: string;
  email: string;
};

export type LLMSettingsPublic = {
  configured: boolean;
  provider?: string | null;
  base_url?: string | null;
  model?: string | null;
  key_last4?: string | null;
  warning?: string | null;
};

export type LLMSettingsUpsert = {
  provider: string;
  api_key?: string | null;
  base_url?: string | null;
  model?: string | null;
};
