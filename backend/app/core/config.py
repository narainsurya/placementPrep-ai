from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env files."""

    app_name: str = "PlacementPrep AI"
    environment: str = "development"
    frontend_origin: str = "http://localhost:5173"

    # Google OAuth 2.0 / OIDC & Institutional Access Control
    google_client_id: str = ""
    allowed_email_domain: str = "psgtech.ac.in"
    allowed_email_regex: str = r"^\d{2}(pc|pw|pd|pt)\d+@psgtech\.ac\.in$"

    # Backend Session JWT
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    # Rate Limiting
    auth_rate_limit_requests: int = 20
    auth_rate_limit_window_seconds: int = 60
    chat_rate_limit_requests: int = 30
    chat_rate_limit_window_seconds: int = 60

    # Vector Store, Database & LLM
    supabase_db_url: str = ""
    local_sqlite_db_path: str = "./data/processed/question_bank.db"
    chroma_persist_dir: str = "./data/chroma_db"
    chroma_collection_name: str = "placement_records"
    chunks_jsonl_path: str = "./data/processed/chunks.jsonl"
    embedding_model_name: str = "all-MiniLM-L6-v2"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3-flash-preview"
    rag_top_k: int = 6

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        """Parse comma-separated allowed frontend origins into a clean list."""
        return [
            origin.strip()
            for origin in self.frontend_origin.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so env files are read once per process."""
    return Settings()
