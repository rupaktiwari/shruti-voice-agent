from io import BytesIO
from pathlib import Path

from fastapi import HTTPException
from pypdf import PdfReader
from sqlalchemy.orm import Session
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.db.models import Document
from app.services.rag_service import rag_service

MAX_UPLOAD_BYTES = 15 * 1024 * 1024


def extract_text(filename: str, content: bytes) -> str:
    if filename.lower().endswith(".pdf"):
        reader = PdfReader(BytesIO(content))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if filename.lower().endswith(".txt"):
        return content.decode("utf-8-sig")
    raise ValueError("Only .pdf and .txt files are supported")


def ingest_document(db: Session, filename: str, content: bytes) -> dict:
    safe_filename = Path(filename).name
    if not safe_filename.lower().endswith((".pdf", ".txt")):
        raise HTTPException(status_code=400, detail="Only .pdf and .txt files are supported")
    if not content:
        raise HTTPException(status_code=400, detail="The file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is larger than 15 MB")

    try:
        text = extract_text(safe_filename, content)
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="Text files must be UTF-8") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    chunks = [chunk for chunk in splitter.split_text(text) if chunk.strip()]
    if not chunks:
        raise HTTPException(
            status_code=400,
            detail="No extractable text found. Scanned pages need a text layer.",
        )

    document = Document(filename=safe_filename, chunk_count=len(chunks))
    db.add(document)
    db.commit()
    db.refresh(document)
    rag_service.upsert_document(document.id, safe_filename, chunks)
    return {
        "document_id": document.id,
        "filename": safe_filename,
        "chunk_count": len(chunks),
    }
