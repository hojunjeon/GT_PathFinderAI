from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


TEXT_ENDPOINT = "https://gms.ssafy.io/gmsapi/api.openai.com/v1/chat/completions"
IMAGE_ENDPOINT = (
    "https://gms.ssafy.io/gmsapi/generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.0-flash-exp-image-generation:generateContent"
)
IMAGE_MODEL = "gemini-2.0-flash-exp-image-generation"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    gms_key: str | None = Field(default=None, alias="GMS_KEY")
    ai_service_token: str = Field(default="dev-ai-service-token", alias="AI_SERVICE_TOKEN")
    text_model: str = Field(default="gpt-5-nano", alias="TEXT_MODEL")
    enable_image_generation: bool = Field(
        default=False,
        alias="ENABLE_IMAGE_GENERATION",
    )
    request_timeout_seconds: float = Field(default=20.0, alias="REQUEST_TIMEOUT_SECONDS")
    max_text_input_chars: int = Field(default=30000, alias="MAX_TEXT_INPUT_CHARS")
    max_image_prompt_chars: int = Field(default=4000, alias="MAX_IMAGE_PROMPT_CHARS")


@lru_cache
def get_settings() -> Settings:
    return Settings()
