from pathlib import Path
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///.local/orgdiff.db"
    data_dir: Path = Path(".local/documents")
    llm_provider: str = "llamacpp"
    llm_base_url: str = "http://127.0.0.1:8080/v1"
    llm_model: str = "orgdiff-qwen"
    llm_api_key: str = Field(default="", repr=False)
    llm_context_size: int = Field(default=4096, ge=1024, le=32768)
    llm_timeout: float = Field(default=180, gt=0, le=600)
    llm_max_output_tokens: int = Field(default=1800, ge=128, le=8192)
    llm_max_concurrency: int = Field(default=1, ge=1, le=2)
    max_upload_mb: int = Field(default=15, ge=1, le=50)
    worker_enabled: bool = True
    job_lease_seconds: int = Field(default=1800, ge=60)

    @field_validator("llm_base_url")
    @classmethod
    def loopback_only(cls, value: str) -> str:
        parsed = urlparse(value)
        if (
            parsed.scheme != "http"
            or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("LLM endpoint must be a local HTTP loopback URL")
        return value.rstrip("/")


def make_provider(settings: Settings):
    from app.llm import LocalLLMProvider

    return LocalLLMProvider(
        provider=settings.llm_provider,
        base_url=settings.llm_base_url,
        model=settings.llm_model,
        context_size=settings.llm_context_size,
        timeout=settings.llm_timeout,
        max_output_tokens=settings.llm_max_output_tokens,
        max_concurrency=settings.llm_max_concurrency,
        api_key=settings.llm_api_key,
    )
