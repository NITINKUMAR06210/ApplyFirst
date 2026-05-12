from pydantic import BaseModel, Field


class LLMSettingsUpsert(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    api_key: str | None = Field(default=None, max_length=4096)
    base_url: str | None = Field(default=None, max_length=2048)
    model: str | None = Field(default=None, max_length=256)


class LLMSettingsPublic(BaseModel):
    configured: bool
    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    key_last4: str | None = None
    warning: str | None = Field(
        default=None,
        description="Non-fatal issue (e.g. stored key cannot be decrypted after SECRET_KEY change).",
    )
