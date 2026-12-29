from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.db.postgres import get_db
from app.db.models import Document
from app.services.ingestion_service import ingest_document
from app.services.rag_service import rag_service

ingestion_router = APIRouter(prefix="/ingest", tags=["ingestion"])


@ingestion_router.post("/document")
async def upload_document(file: UploadFile = File(...), db: Session = Depends(get_db)):
    content = await file.read()
    return ingest_document(db, file.filename or "", content)


@ingestion_router.get("/documents")
async def list_documents(db: Session = Depends(get_db)):
    return [
        {
            "document_id": document.id,
            "filename": document.filename,
            "chunk_count": document.chunk_count,
            "uploaded_at": document.uploaded_at,
        }
        for document in db.query(Document).order_by(Document.uploaded_at.desc()).all()
    ]


@ingestion_router.delete("/documents/{document_id}")
async def delete_document(document_id: int, db: Session = Depends(get_db)):
    document = db.get(Document, document_id)
    if document is None:
        return {"status": "not_found", "document_id": document_id}
    rag_service.delete_document(document_id)
    db.delete(document)
    db.commit()
    return {"status": "deleted", "document_id": document_id}
