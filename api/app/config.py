"""Settings read from environment variables, or from the repo's .env file in development."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends
from pydantic import PositiveInt, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://quorum:quorum@localhost:5432/quorum"
    qdrant_url: str = "http://localhost:6333"
    use_fakes: bool = True  # true = stub Memory, checker and model calls (no paid calls)
    # Which Memory the adapter uses. "lite" also needs USE_FAKES=false, since fakes win.
    rfp_dir: Path = Path.home() / ".quorum" / "rfps"
    memory_backend: Literal["fake", "lite"] = "fake"
    memory_search_timeout_seconds: PositiveInt = 10
    memory_files_dir: Path = Path.home() / ".quorum" / "memory-files"
    # Memory's free local models (FastEmbed names). "none" turns the reranker off.
    memory_dense_model: str = "BAAI/bge-large-en-v1.5"
    memory_reranker: str = "BAAI/bge-reranker-base"
    # Local testing only, while Memory (M4) and the claim checker (M5) are not built: with
    # use_fakes on, still send model calls to the real model (llm_*). Each call is billed.
    # The fake checker marks any cited claim Supported, so this never runs without the dev
    # login (see `_real_model_only_in_development`).
    use_real_model: bool = False
    web_origin: str = "http://localhost:3000"  # the only origin allowed by CORS
    # Dev login: pick a seeded user with no password. Local development and the demo only.
    dev_login: bool = False
    # Signs the session cookie. Required unless dev_login is on (then a fixed dev value is used).
    session_secret: str | None = None
    # One bare Git repo per document lives here. Keep it outside synced folders (OneDrive).
    document_repos_dir: Path = Path.home() / ".quorum" / "document-repos"
    # Pandoc for the format check. Unset: the one bundled with Quarto, else the one on PATH.
    pandoc_path: Path | None = None
    # Quarto for rendering Word and PDF. Unset: the one on PATH or the default install.
    quarto_path: Path | None = None
    # How Quarto runs. Only "local" for now: no Docker (ADR-0007, changed 2026-12-09).
    render_runner: Literal["local"] = "local"
    # The whole render, per attempt; on timeout Quarto and everything it started is killed.
    render_timeout_seconds: PositiveInt = 180
    # A render bigger than this is refused rather than stored.
    render_max_output_mb: PositiveInt = 50
    # Quorum's Quarto extension (gap and input shortcodes) and, later, company templates.
    templates_dir: Path = REPO_ROOT / "templates"
    # Finished Word and PDF exports. Keep it outside synced folders (OneDrive).
    render_dir: Path = Path.home() / ".quorum" / "renders"
    # Draft exports of an earlier save are removed after this many days unused (nightly).
    render_keep_draft_days: PositiveInt = 7
    # Nightly `git bundle` backups of every document repo, one folder per day.
    backup_dir: Path = Path.home() / ".quorum" / "backups"
    backup_keep_days: int = 7
    # Fireflies.ai (Meeting import). SecretStr prints as ********** so the key never
    # reaches logs or error messages; only the Fireflies client unwraps it.
    fireflies_api_key: SecretStr | None = None
    fireflies_api_url: str = "https://api.fireflies.ai/graphql"

    # Model calls (app/llm.py), when use_fakes is off. Any OpenAI-compatible endpoint:
    # by default GPT through Puter; OpenAI is https://api.openai.com/v1/, a local Ollama is
    # http://localhost:11434/v1/ (any key).
    llm_base_url: str = "https://api.puter.com/puterai/openai/v1/"
    # For Puter: an auth token from puter.com/dashboard → API token. Never logged.
    llm_api_key: SecretStr | None = None
    llm_model: str = "gpt-5.4-nano"
    # Generate (M7): sections written at the same time, and passages given to each writer.
    generation_parallel_sections: PositiveInt = 4
    generation_evidence_per_section: PositiveInt = 8
    # M10: the most sections one "whole document" suggestion may rewrite (cost cap).
    suggestion_max_sections: PositiveInt = 20

    @model_validator(mode="after")
    def _real_model_only_in_development(self) -> "Settings":
        if self.use_real_model and not self.dev_login:
            raise ValueError(
                "USE_REAL_MODEL is for local testing with the dev login only: with it, the "
                "fake claim checker marks claims Supported without a real check."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


def get_repos_dir() -> Path:
    return get_settings().document_repos_dir


ReposDir = Annotated[Path, Depends(get_repos_dir)]
