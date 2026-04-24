from langchain_core.documents import Document
from rank_bm25 import BM25Okapi

from app.core.config import settings
from app.rag.indexer import get_vector_store


class HybridRetriever:

    def __init__(self, topic_id: str | None = None, collection_name: str = "quiz_forge"):
        self.topic_id = topic_id
        self.vector_store = get_vector_store(collection_name)
        self._filter = {"topic_id": topic_id} if topic_id else {}

    def _vector_search(self, query: str, k: int) -> list[Document]:
        return self.vector_store.similarity_search(query, k=k, filter=self._filter)

    def _bm25_rerank(self, query: str, docs: list[Document], k: int) -> list[Document]:
        if not docs:
            return docs
        tokenized_corpus = [doc.page_content.lower().split() for doc in docs]
        bm25 = BM25Okapi(tokenized_corpus)
        scores = bm25.get_scores(query.lower().split())
        ranked = sorted(zip(scores, docs), key=lambda x: x[0], reverse=True)
        return [doc for _, doc in ranked[:k]]

    def retrieve(self, query: str, k: int | None = None) -> list[Document]:
        k = k or settings.retriever_top_k
        candidates = self._vector_search(query, k=k * 3)
        return self._bm25_rerank(query, candidates, k=k)


def get_retriever(topic_id: str | None = None) -> HybridRetriever:
    return HybridRetriever(topic_id=topic_id)
