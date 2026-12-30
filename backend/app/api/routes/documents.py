"""Knowledge-base routes: upload (auto-ingested), list, search, delete."""

from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies import get_current_user, get_db
from backend.app.config import get_settings
from backend.app.database.connection import async_session_factory
from backend.app.database.models import Document, User
from backend.app.rag import service as rag
from backend.app.schemas.documents import (
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])
settings = get_settings()
logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


async def ingest_in_background(document_id: uuid.UUID) -> None:
    async with async_session_factory() as session:
        document = await session.get(Document, document_id)
        if document is None:
            return
        try:
            await rag.ingest_document(session, document)
        except Exception:
            pass  # status "error" and the message were recorded by ingest_document
        await session.commit()


async def _get_owned(db: AsyncSession, document_id: uuid.UUID, user: User) -> Document:
    document = (await db.execute(
        select(Document).where(Document.id == document_id, Document.uploaded_by == user.id)
    )).scalar_one_or_none()
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return document


@router.post("/upload", response_model=DocumentUploadResponse,
             status_code=status.HTTP_201_CREATED)
async def upload_document(
    background: BackgroundTasks,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    file: Annotated[UploadFile, File()],
) -> dict[str, Any]:
    """Upload a PDF, DOCX, TXT or Markdown file; it is chunked and embedded in the background."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            f"Unsupported file type '{ext}'. Allowed: "
                            f"{', '.join(sorted(ALLOWED_EXTENSIONS))}")

    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB")
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is empty")

    # Stored under a generated name: the user's filename never touches the filesystem path.
    document_id = uuid.uuid4()
    folder = Path(settings.UPLOAD_DIR) / str(user.id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{document_id}{ext}"
    path.write_bytes(content)

    document = Document(id=document_id, uploaded_by=user.id,
                        filename=Path(file.filename).name[:500], file_path=str(path),
                        file_type=ext.lstrip("."), file_size_bytes=len(content),
                        status="pending")
    db.add(document)
    await db.commit()
    background.add_task(ingest_in_background, document_id)

    return {"id": document.id, "filename": document.filename, "file_type": document.file_type,
            "file_size_bytes": document.file_size_bytes, "status": document.status,
            "message": "Uploaded. Indexing has started."}


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    skip: int = 0,
    limit: int = 100,
) -> dict[str, Any]:
    base = select(Document).where(Document.uploaded_by == user.id)
    total = (await db.execute(select(func.count()).select_from(base.subquery()))).scalar() or 0
    rows = (await db.execute(
        base.order_by(Document.created_at.desc()).offset(skip).limit(limit)
    )).scalars().all()
    return {"items": rows, "total": total}


@router.get("/search")
async def search_documents(
    q: str,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    top_k: int = 5,
) -> dict[str, Any]:
    """Run the same hybrid search the agent uses (handy for checking retrieval quality)."""
    hits = await rag.search(db, q, user.id, top_k=max(1, min(top_k, 20)), role=user.role)
    return {"query": q, "results": hits}


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Document:
    return await _get_owned(db, document_id, user)


@router.post("/{document_id}/reindex", response_model=DocumentResponse)
async def reindex_document(
    document_id: uuid.UUID,
    background: BackgroundTasks,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Document:
    document = await _get_owned(db, document_id, user)
    document.status = "pending"
    await db.commit()
    background.add_task(ingest_in_background, document.id)
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    document = await _get_owned(db, document_id, user)
    Path(document.file_path).unlink(missing_ok=True)
    await db.delete(document)
