import uuid

from langchain_huggingface import HuggingFaceEmbeddings
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    PayloadSchemaType,
    VectorParams,
)

from app.core.logging_config import get_logger
from app.core.settings import settings

logger = get_logger(__name__)

COLLECTION_NAME = "shruti_documents"
VECTOR_SIZE = 384


class RAGService:
    def __init__(self):
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        )
        self.client = QdrantClient(url=settings.qdrant_url)

    def ensure_collection(self) -> None:
        names = [item.name for item in self.client.get_collections().collections]
        if COLLECTION_NAME not in names:
            self.client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
            )
        try:
            self.client.create_payload_index(
                collection_name=COLLECTION_NAME,
                field_name="document_id",
                field_schema=PayloadSchemaType.INTEGER,
            )
        except Exception:
            logger.debug("Qdrant document_id payload index already exists")

    def upsert_document(self, document_id: int, filename: str, chunks: list[str]) -> None:
        embeddings = self.embeddings.embed_documents(chunks)
        points = [
            PointStruct(
                id=str(uuid.uuid4()),
                vector=embedding,
                payload={
                    "document_id": document_id,
                    "filename": filename,
                    "chunk_index": index,
                    "text": chunk,
                },
            )
            for index, (chunk, embedding) in enumerate(zip(chunks, embeddings))
        ]
        if points:
            self.client.upsert(collection_name=COLLECTION_NAME, points=points)

    def retrieve(self, query: str, document_id: int, k: int = 5) -> list[dict]:
        return self._retrieve(query, k, document_id=document_id)

    def retrieve_all(self, query: str, k: int = 5) -> list[dict]:
        return self._retrieve(query, k)

    def _retrieve(
        self,
        query: str,
        k: int,
        document_id: int | None = None,
    ) -> list[dict]:
        query_embedding = self.embeddings.embed_query(query)
        query_filter = None
        if document_id is not None:
            query_filter = Filter(must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
            ])
        result = self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_embedding,
            query_filter=query_filter,
            limit=k,
        )
        citations = []
        for point in result.points:
            payload = point.payload or {}
            if payload.get("text"):
                citations.append({
                    "document_id": payload["document_id"],
                    "filename": payload.get("filename", "document"),
                    "chunk_index": payload.get("chunk_index", 0),
                    "text": payload["text"],
                    "score": point.score,
                })
        return citations

    def delete_document(self, document_id: int) -> None:
        self.client.delete(
            collection_name=COLLECTION_NAME,
            points_selector=Filter(must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=document_id),
                )
            ]),
        )


rag_service = RAGService()
