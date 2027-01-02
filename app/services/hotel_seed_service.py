from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models import Document
from app.services.ingestion_service import ingest_document


KNOWLEDGE_DIRECTORY = Path(__file__).resolve().parents[2] / "knowledge" / "raag_hotel"


def seed_raag_hotel_documents(db: Session) -> list[str]:
    seeded = []
    for path in sorted(KNOWLEDGE_DIRECTORY.glob("*.txt")):
        existing = db.query(Document).filter_by(filename=path.name).first()
        if existing is not None:
            continue
        ingest_document(db, path.name, path.read_bytes())
        seeded.append(path.name)
    return seeded
