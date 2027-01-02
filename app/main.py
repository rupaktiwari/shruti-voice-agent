from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.ws_routes import ws_router
from app.services.ml_model import shruti_engine
from app.api.converse_routes import converse_router
from app.api.tts_routes import tts_router
from app.api.ingestion_routes import ingestion_router
from app.db.postgres import Base, engine, SessionLocal
from app.services.rag_service import rag_service
from app.api.hotel_routes import hotel_router
from app.services.hotel_seed_service import seed_raag_hotel_documents

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Project Shruti is starting...")
    Base.metadata.create_all(bind=engine)
    rag_service.ensure_collection()
    shruti_engine.load_model()
    with SessionLocal() as db:
        seeded = seed_raag_hotel_documents(db)
        if seeded:
            print(f"Seeded Hotel Raag knowledge: {', '.join(seeded)}")
    yield
    print("Shutting down...")

app = FastAPI(
    title="Project Shruti API",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(ws_router)
app.include_router(converse_router)
app.include_router(tts_router)
app.include_router(ingestion_router)
app.include_router(hotel_router)

@app.get("/")
def health_check():
    return {"message": "Namaste! Project Shruti is ready to listen."}


