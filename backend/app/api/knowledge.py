import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.topic import Topic
from app.rag.chunker import chunk_file, chunk_text
from app.rag.indexer import delete_by_topic, index_documents

router = APIRouter(prefix="/knowledge", tags=["knowledge"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".md", ".txt", ".rst"}


class TopicCreate(BaseModel):
    name: str
    description: str = ""


class TopicResponse(BaseModel):
    id: str
    name: str
    description: str


@router.get("/topics", response_model=list[TopicResponse])
async def list_topics(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Topic).order_by(Topic.created_at.desc()))
    return result.scalars().all()


@router.post("/topics", response_model=TopicResponse, status_code=201)
async def create_topic(body: TopicCreate, db: AsyncSession = Depends(get_db)):
    topic = Topic(name=body.name, description=body.description)
    db.add(topic)
    await db.commit()
    await db.refresh(topic)
    return topic


@router.delete("/topics/{topic_id}", status_code=204)
async def delete_topic(topic_id: str, db: AsyncSession = Depends(get_db)):
    topic = await db.get(Topic, topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")
    delete_by_topic(topic_id)
    await db.delete(topic)
    await db.commit()


@router.post("/topics/{topic_id}/upload", status_code=202)
async def upload_document(topic_id: str, file: UploadFile, db: AsyncSession = Depends(get_db)):
    topic = await db.get(Topic, topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=422, detail=f"File type not supported: {suffix}")

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = Path(tmp.name)

    try:
        chunks = chunk_file(tmp_path, topic_id)
        ids = index_documents(chunks)
        return {"indexed_chunks": len(ids), "filename": file.filename}
    finally:
        tmp_path.unlink(missing_ok=True)


class TextIngest(BaseModel):
    text: str
    source: str = "manual"


@router.post("/topics/{topic_id}/ingest-text", status_code=202)
async def ingest_text(topic_id: str, body: TextIngest, db: AsyncSession = Depends(get_db)):
    topic = await db.get(Topic, topic_id)
    if not topic:
        raise HTTPException(status_code=404, detail="Topic not found")

    chunks = chunk_text(body.text, topic_id, source=body.source)
    ids = index_documents(chunks)
    return {"indexed_chunks": len(ids)}
