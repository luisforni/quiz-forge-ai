from enum import StrEnum
from functools import lru_cache

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel

from app.core.config import settings


class LLMProvider(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GROQ = "groq"
    OLLAMA = "ollama"


def create_llm(
    provider: str | None = None,
    model: str | None = None,
    temperature: float = 0.7,
    streaming: bool = False,
    **kwargs,
) -> BaseChatModel:
    provider = provider or settings.llm_provider
    model = model or settings.llm_model

    match LLMProvider(provider):
        case LLMProvider.OPENAI:
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model=model,
                temperature=temperature,
                streaming=streaming,
                api_key=settings.openai_api_key,
                **kwargs,
            )

        case LLMProvider.ANTHROPIC:
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(
                model=model,
                temperature=temperature,
                streaming=streaming,
                api_key=settings.anthropic_api_key,
                **kwargs,
            )

        case LLMProvider.GROQ:
            from langchain_groq import ChatGroq
            return ChatGroq(
                model=model,
                temperature=temperature,
                streaming=streaming,
                api_key=settings.groq_api_key,
                **kwargs,
            )

        case LLMProvider.OLLAMA:
            from langchain_ollama import ChatOllama
            return ChatOllama(
                model=model,
                temperature=temperature,
                base_url=settings.ollama_base_url,
                request_timeout=90.0,
                **kwargs,
            )

        case _:
            raise ValueError(f"Unknown LLM provider: {provider}")


def create_embeddings(
    provider: str | None = None,
    model: str | None = None,
) -> Embeddings:
    provider = provider or settings.embedding_provider
    model = model or settings.embedding_model

    match LLMProvider(provider):
        case LLMProvider.OPENAI:
            from langchain_openai import OpenAIEmbeddings
            return OpenAIEmbeddings(model=model, api_key=settings.openai_api_key)

        case LLMProvider.OLLAMA:
            from langchain_ollama import OllamaEmbeddings
            return OllamaEmbeddings(model=model, base_url=settings.ollama_base_url)

        case _:
            raise ValueError(f"Embeddings not supported for provider: {provider}")


@lru_cache(maxsize=1)
def get_embeddings() -> Embeddings:
    return create_embeddings()
