from langchain_core.documents import Document
from langchain_postgres import PGVector

from app.core.config import settings
from app.llm.factory import get_embeddings

_PG_CONNECTION = settings.database_url.replace("postgresql+asyncpg://", "postgresql+psycopg://")


def get_vector_store(collection_name: str = "quiz_forge") -> PGVector:
    return PGVector(
        embeddings=get_embeddings(),
        collection_name=collection_name,
        connection=_PG_CONNECTION,
        use_jsonb=True,
    )


def index_documents(documents: list[Document], collection_name: str = "quiz_forge") -> list[str]:
    store = get_vector_store(collection_name)
    return store.add_documents(documents)


def delete_by_topic(topic_id: str, collection_name: str = "quiz_forge") -> None:
    store = get_vector_store(collection_name)
    store.delete(filter={"topic_id": topic_id})
