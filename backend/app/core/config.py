from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://quizforge:quizforge@localhost:5432/quizforge"

    llm_provider: str = "ollama"
    llm_model: str = "llama3.2"

    openai_api_key: str = ""
    anthropic_api_key: str = ""
    groq_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    embedding_provider: str = "ollama"
    embedding_model: str = "nomic-embed-text"

    chunk_size: int = 1000
    chunk_overlap: int = 200
    retriever_top_k: int = 5
    bm25_weight: float = 0.4
    vector_weight: float = 0.6

    app_name: str = "Quiz Forge AI"
    debug: bool = False
    cors_origins: list[str] = Field(default=["http://localhost:3000"])


settings = Settings()
