from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str | None = None
    google_api_key: str | None = None
    voyage_api_key: str | None = None
    voyage_rpm: int | None = 3  # Voyage free tier: 3 RPM. Set to None on paid plans.

    # Pick "gemini" (free tier), "anthropic", or "ollama" (local). Default: gemini.
    llm_provider: str = "gemini"
    gemini_model: str = "gemini-2.5-flash"
    ollama_model: str = "qwen2.5:7b-instruct"
    ollama_base_url: str = "http://localhost:11434"

    # Pick "google" (free tier, generous), "voyage" (free tier, 3 RPM), or "ollama" (local).
    embedding_provider: str = "google"
    embedding_model: str | None = None  # provider-specific default if unset
    ollama_embed_model: str = "nomic-embed-text"

    langsmith_tracing: bool = False
    langsmith_api_key: str | None = None
    langsmith_project: str = "llc-capstone"

    supervisor_model: str = "claude-opus-4-7"
    agent_model: str = "claude-sonnet-4-6"
    grader_model: str = "claude-haiku-4-5-20251001"

    weaviate_url: str = "http://localhost:8080"
    weaviate_grpc_port: int = 50051
    weaviate_api_key: str | None = None
    sqlite_path: str = "./data/llc.db"

    target_language: str = "es"


settings = Settings()
