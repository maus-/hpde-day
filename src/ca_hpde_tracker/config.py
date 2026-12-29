import os
from pathlib import Path

from pydantic import Field, SecretStr, field_validator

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
    llm_max_calls: int = Field(default=60, ge=0)
    llm_budget_usd: float = Field(default=2, ge=0)
    input_price: float | None = Field(default=None, ge=0)
    output_price: float | None = Field(default=None, ge=0)
    discovery_llm_max_calls: int = Field(default=20, ge=0)
    enrichment_max_events: int = Field(default=60, ge=0)
    enrichment_max_claims: int = Field(default=40, ge=0)
    rules_max_links: int = Field(default=2, ge=0, le=5)
    rules_model: str = "gpt-6-luna"
    rules_input_price: float | None = Field(default=None, ge=0)
    rules_output_price: float | None = Field(default=None, ge=0)
    decisions_enabled: bool = True
    decisions_model: str = "gpt-6-luna"
    decisions_input_price: float = Field(default=0.1, ge=0)
    decisions_min_confidence: float = Field(default=0.85, ge=0, le=1)
    # GoatCounter site code (the "code" in code.goatcounter.com). Unset, the
    # published page counts nothing and contacts no other host.
    goatcounter_site: str | None = Field(
        default=None, pattern=r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$"
    )

    @field_validator("goatcounter_site", mode="before")
    @classmethod
    def blank_site_is_unset(cls, value):
        return value or None

    @classmethod
    def from_env(cls) -> "Settings":
        values = {}
        for field in cls.model_fields:
            key = "OPENAI_API_KEY" if field == "openai_key" else f"CA_HPDE_{field.upper()}"
            if key in os.environ:
                value = os.environ[key]
                values[field] = value.split(",") if field in {"sources", "club_urls"} else value
        return cls.model_validate(values)
