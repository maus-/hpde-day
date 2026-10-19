import os
from pathlib import Path

from pydantic import Field, SecretStr

from .models import Model


class Settings(Model):
    cache_dir: Path = Path.home() / ".cache" / "ca-hpde-tracker"
    output_dir: Path = Path(".")
    cache_ttl: int = Field(default=43200, ge=0)
    host_interval: float = Field(default=2, ge=0)
    timeout: float = Field(default=20, gt=0)
    retries: int = Field(default=2, ge=0, le=5)
    max_pages: int = Field(default=10, ge=1)
    max_details: int = Field(default=40, ge=0)
    max_bytes: int = Field(default=10 * 1024 * 1024, ge=1)
    source_bytes: int = Field(default=50 * 1024 * 1024, ge=1)
    sources: list[str] = Field(default_factory=list)
    club_urls: list[str] = Field(default_factory=list)
    browser: bool = False
    openai_key: SecretStr | None = None
    openai_model: str = "gpt-4.1-mini"
    llm_max_calls: int = Field(default=10, ge=0)
    llm_budget_usd: float = Field(default=2, ge=0)
    input_price: float | None = Field(default=None, ge=0)
    output_price: float | None = Field(default=None, ge=0)

    @classmethod
    def from_env(cls) -> "Settings":
        values = {}
        for field in cls.model_fields:
            key = "OPENAI_API_KEY" if field == "openai_key" else f"CA_HPDE_{field.upper()}"
            if key in os.environ:
                value = os.environ[key]
                values[field] = value.split(",") if field in {"sources", "club_urls"} else value
        return cls.model_validate(values)
