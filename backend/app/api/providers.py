from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import settings

router = APIRouter(prefix="/providers", tags=["providers"])

PROVIDER_MODELS = {
    "openai": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"],
    "anthropic": ["claude-sonnet-4-6", "claude-haiku-4-5-20251001", "claude-opus-4-7"],
    "groq": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"],
    "ollama": ["llama3.2", "llama3.1", "mistral", "qwen2.5", "nomic-embed-text"],
}


class ProviderInfo(BaseModel):
    name: str
    models: list[str]
    active: bool


@router.get("", response_model=list[ProviderInfo])
async def list_providers():
    active = settings.llm_provider
    return [
        ProviderInfo(name=name, models=models, active=(name == active))
        for name, models in PROVIDER_MODELS.items()
    ]


@router.get("/current")
async def current_provider():
    return {
        "provider": settings.llm_provider,
        "model": settings.llm_model,
        "embedding_provider": settings.embedding_provider,
        "embedding_model": settings.embedding_model,
    }
