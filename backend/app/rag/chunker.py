from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings


def _load_raw(file_path: Path) -> list[Document]:
    suffix = file_path.suffix.lower()

    if suffix == ".pdf":
        from langchain_community.document_loaders import PyPDFLoader
        return PyPDFLoader(str(file_path)).load()

    if suffix in {".docx", ".doc"}:
        from langchain_community.document_loaders import Docx2txtLoader
        return Docx2txtLoader(str(file_path)).load()

    if suffix in {".md", ".txt", ".rst"}:
        from langchain_community.document_loaders import TextLoader
        return TextLoader(str(file_path), encoding="utf-8").load()

    raise ValueError(f"Unsupported file type: {suffix}")


def chunk_file(file_path: Path, topic_id: str) -> list[Document]:
    docs = _load_raw(file_path)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        add_start_index=True,
    )
    chunks = splitter.split_documents(docs)
    for chunk in chunks:
        chunk.metadata["topic_id"] = topic_id
        chunk.metadata["source_file"] = file_path.name
    return chunks


def chunk_text(text: str, topic_id: str, source: str = "manual") -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        add_start_index=True,
    )
    docs = splitter.create_documents([text])
    for doc in docs:
        doc.metadata["topic_id"] = topic_id
        doc.metadata["source_file"] = source
    return docs
