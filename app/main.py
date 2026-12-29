from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.api.routes import router
from app.api.ws_routes import ws_router
from app.services.ml_model import shruti_engine
from app.api.converse_routes import converse_router
from app.api.tts_routes import tts_router
from app.api.ingestion_routes import ingestion_router
from app.db.postgres import engine
from app.db.models import Document
from app.services.rag_service import rag_service

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Project Shruti is starting...")
    Document.metadata.create_all(bind=engine)
    rag_service.ensure_collection()
    shruti_engine.load_model()
    yield
    print("Shutting down...")

app = FastAPI(
    title="Project Shruti API",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(router)
app.include_router(ws_router)
app.include_router(converse_router)
app.include_router(tts_router)
app.include_router(ingestion_router)

@app.get("/")
def health_check():
    return {"message": "Namaste! Project Shruti is ready to listen."}


