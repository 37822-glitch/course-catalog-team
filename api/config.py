"""Server settings. Display the variable name, never the supplied secret, on failure."""

import os
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    database_url: str = Field(min_length=1, repr=False)
    secret_key: str = Field(min_length=32, repr=False)
    access_token_minutes: int = Field(default=15, gt=0)
    env: Literal["development", "production"] = "development"
    frontend_origin: str = "http://localhost:3000"
    graphql_introspection: bool = True
    admin_email: str | None = None
    admin_password: str | None = Field(default=None, repr=False)
    video_dir: Path = Path("/data/videos")
    max_video_mb: int = Field(default=50, gt=0)
    ai_mode: Literal["mock", "live"] = "mock"
    openai_api_key: str | None = Field(default=None, repr=False)
    openai_model: str = "gpt-4.1-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = Field(default=1536, gt=0)
    search_min_score: float = Field(default=0.12, ge=-1, le=1)

    @field_validator("frontend_origin")
    @classmethod
    def validate_origins(cls, value: str) -> str:
        for origin in value.split(","):
            url = urlsplit(origin.strip())
            if (
                url.scheme not in ("https", "http")
                or not url.hostname
                or "*" in origin
                or url.username is not None
                or url.query
                or url.fragment
                or url.path not in ("", "/")
            ):
                raise ValueError("Expected an exact HTTP(S) origin")
        return value

    @property
    def origins(self) -> list[str]:
        return [item.strip().rstrip("/") for item in self.frontend_origin.split(",")]

    @property
    def production(self) -> bool:
        return self.env == "production"


# Compose exec starts another process with the original placeholders. The
# shared boot hook substitutes only secrets generated for local development.
if os.getenv("SECRET_KEY") == "GENERATE" or ":GENERATE@" in os.getenv(
    "DATABASE_URL", ""
):
    from boot import configure

    configure()

try:
    settings = Settings()
except ValidationError as exc:
    problems = ", ".join(
        f"{error['loc'][0].upper()} ({error['msg']})" for error in exc.errors()
    )
    raise SystemExit("Invalid configuration: " + problems) from None
