from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    anthropic_api_key: str | None = None
    voyage_api_key: str | None = None

    langsmith_tracing: bool = False
    langsmith_api_key: str | None = None
    langsmith_project: str = "llc-capstone"

    supervisor_model: str = "claude-opus-4-7"
    agent_model: str = "claude-sonnet-4-6"
    grader_model: str = "claude-haiku-4-5-20251001"

    chroma_persist_dir: str = "./data/chroma"
    sqlite_path: str = "./data/llc.db"

    target_language: str = "es"


settings = Settings()
