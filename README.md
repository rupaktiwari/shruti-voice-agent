# Shruti - Hotel Raag AI Voice Concierge

Shruti is an end-to-end Nepali AI voice concierge for **Hotel Raag**, an
imaginary boutique hotel. Guests can speak or type questions about hotel
services, receive answers grounded in uploaded hotel documents, make room
reservations, and escalate requests to hotel staff.

The project combines a locally hosted quantized Nepali ASR model, retrieval-
augmented generation, PostgreSQL transactions, Redis conversation state,
Qdrant vector search, a Groq-powered LLM, and text-to-speech in a React and
FastAPI application.

## Why this project is notable

Shruti is more than a voice chatbot. It demonstrates how a multilingual voice
interface can interact with a complete backend workflow:

- Transcribes guest audio with a locally quantized Nepali Wav2Vec2-BERT model
- Answers hotel questions only from relevant Hotel Raag knowledge
- Refuses unrelated general-knowledge questions instead of hallucinating
- Greets guests and handles bookings and manager escalations as separate routes
- Extracts structured Nepali booking details from conversation
- Requests missing booking fields and asks for explicit confirmation
- Stores confirmed reservations and support tickets in PostgreSQL
- Keeps recent conversation and temporary booking drafts in Redis
- Retrieves hotel information from a Qdrant vector collection
- Provides a responsive React interface for typing, recording, and playback

## Demo features

### Hotel information through RAG

The application uses hotel policy and service documents stored in
`knowledge/raag_hotel/`. At startup, the documents are inserted into PostgreSQL
document metadata and indexed in Qdrant.

Example questions include:

- "What time is breakfast served?"
- "What are the check-in and check-out times?"
- "Where can I find the Wi-Fi password?"
- "What are the hotel quiet hours?"

Questions outside the indexed Hotel Raag knowledge are intentionally not
answered as general knowledge.

### Conversational hotel booking

The `/converse` endpoint can detect a booking request and ask for missing
details. A conversational draft can collect:

- Guest name
- Email
- Phone number
- Room type
- Check-in date
- Check-out date
- Guest count
- Special requests

Before writing to PostgreSQL, Shruti presents the details and requires an
explicit confirmation. Duplicate reservations are detected through the same
email, room, check-in, and check-out values.

### Manager escalation tickets

When a guest asks to speak with a manager or indicates an important unresolved
issue, Shruti creates a high-priority support ticket containing:

- The request message
- The conversation thread ID
- Priority
- Open ticket status
- Creation timestamp

### Voice and text interaction

- Browser microphone recording
- Server-side batch Nepali ASR
- Text input for guests who prefer to type
- Conversation history
- TTS audio playback
- RAG source citations
- Responsive desktop and mobile interface

## Architecture

```text
React + TypeScript + Tailwind
        |
        | REST API
        v
FastAPI
  |
  +-- Local quantized Nepali ASR model
  |     Wav2Vec2-BERT + Silero VAD
  |
  +-- Concierge orchestrator
  |     greeting | RAG | booking | manager escalation
  |
  +-- Qdrant ---------------- Indexed Hotel Raag knowledge
  |
  +-- PostgreSQL ------------ Document metadata, bookings, support tickets
  |
  +-- Redis ----------------- Conversation history and booking drafts
  |
  +-- Groq / LangChain ------ Structured extraction and grounded answers
  |
  +-- Text-to-speech -------- WAV audio response
```

PostgreSQL is used for durable application records. Redis stores temporary
session state and conversation history. Qdrant stores searchable document
chunks and embeddings. ASR, TTS, and the LLM are services connected through
the FastAPI orchestrator rather than directly by the React interface.

## Technology stack

### Backend

- Python 3.11
- FastAPI
- SQLAlchemy 2
- PostgreSQL
- Redis
- Qdrant
- Pydantic
- LangChain
- Groq
- Hugging Face Transformers
- PyTorch
- Silero VAD
- PyPDF

### Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- Lucide icons
- Browser MediaRecorder API

### Infrastructure

- Docker
- Docker Compose
- nginx for the production React build

## Project structure

```text
app/
  api/
    converse_routes.py       Conversation and intent routing endpoint
    hotel_routes.py          Booking and support-ticket REST endpoints
    ingestion_routes.py      Hotel document management endpoints
    routes.py                Batch ASR endpoint
    tts_routes.py            Text-to-speech endpoint
    ws_routes.py             Streaming ASR WebSocket
  core/
    settings.py              Environment configuration
  db/
    models.py                SQLAlchemy database models
    postgres.py              Engine and database session setup
  schemas/
    hotel.py                 Pydantic booking and ticket schemas
  services/
    booking_service.py       Booking extraction and PostgreSQL operations
    hotel_seed_service.py    Startup knowledge seeding
    ingestion_service.py     PDF and text extraction
    llm_service.py           Groq model configuration
    ml_model.py              Quantized local Nepali ASR model
    orchestrator_service.py  Concierge routing and conversation behavior
    rag_service.py           Embedding and Qdrant retrieval
    tts_service.py           Speech synthesis
    conversation_log_service.py
                             Redis conversation and booking draft state

frontend-react/
  src/
    App.tsx                  Main concierge interface
    api.ts                   FastAPI REST client
    useRecorder.ts           Browser microphone recording hook

knowledge/
  raag_hotel/
    hotel_overview.txt       Hotel identity and general information
    services.txt             Dining, pool, spa, laundry, and Wi-Fi services
    guest_rules.txt          Check-in, quiet hours, smoking, and guest rules

tests/
  test_hotel_concierge.py
  test_document_ingestion.py
  test_streaming_vad.py

docker-compose.yml
dockerfile
pyproject.toml
```

## Database models

### Document

Stores uploaded or seeded document metadata:

- Filename
- Chunk count
- Upload timestamp

Document text and vector embeddings are stored in Qdrant.

### Booking

Stores a confirmed Hotel Raag reservation:

- Guest name
- Email
- Optional phone
- Room type
- Check-in date
- Check-out date
- Guest count
- Special requests
- Status
- Creation timestamp

### SupportTicket

Stores manager escalation requests:

- Guest name and email
- Subject
- Message
- Priority
- Status
- Conversation thread ID
- Creation timestamp

## Prerequisites

- Python 3.11+
- `uv`
- Docker and Docker Compose
- Node.js 22+ for direct frontend development
- A Groq API key
- The quantized ASR model directory under `quantized_shruti_model/`

The ASR model directory must contain:

```text
quantized_shruti_model/
  added_tokens.json
  processor_config.json
  quantized_model.pt
  tokenizer_config.json
  vocab.json
```

The `quantized_model.pt` file is not stored in Git.

## Environment configuration

Create a `.env` file in the project root:

```dotenv
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5434/shruti
REDIS_URL=redis://localhost:6380/0
QDRANT_URL=http://localhost:6335
```

Docker Compose overrides these service addresses internally so the backend uses
PostgreSQL, Redis, and Qdrant through the Compose network.

## Running the complete application

Build and start PostgreSQL, Redis, Qdrant, FastAPI, and the React frontend:

```bash
docker compose up --build
```

Open the application:

```text
http://localhost:5173
```

FastAPI documentation:

```text
http://localhost:8000/docs
```

The React container serves the production build through nginx on port 5173.

## Running in development mode

Start infrastructure services:

```bash
docker compose up -d postgres redis qdrant
```

Start the FastAPI backend:

```bash
uv run fastapi dev app/main.py --host 127.0.0.1 --port 8000
```

Start React in a second terminal:

```bash
cd frontend-react
npm install
npm run dev
```

React development mode is available at:

```text
http://localhost:5173
```

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Health check |
| `POST` | `/transcribe` | Transcribe uploaded audio |
| `POST` | `/converse` | Send a typed or ASR-transcribed concierge message |
| `GET` | `/conversations` | List recent conversation threads |
| `GET` | `/conversations/{thread_id}` | Retrieve one conversation |
| `POST` | `/tts` | Convert text to WAV speech |
| `POST` | `/ingest/document` | Upload and index a PDF or UTF-8 text document |
| `GET` | `/ingest/documents` | List indexed documents |
| `DELETE` | `/ingest/documents/{document_id}` | Delete document metadata and vectors |
| `POST` | `/hotel/bookings` | Create a structured booking |
| `GET` | `/hotel/bookings` | List bookings |
| `GET` | `/hotel/bookings/{booking_id}` | Retrieve a booking |
| `POST` | `/hotel/tickets` | Create a manager support ticket |
| `GET` | `/hotel/tickets` | List support tickets |
| `WS` | `/ws/transcribe` | Streaming speech transcription |

Document uploads are administrative operations. The guest-facing React
interface intentionally exposes conversation, voice, and text controls rather
than document-upload controls.

## Testing

Run the available tests:

```bash
uv run pytest
```

Run focused hotel workflow tests:

```bash
uv run pytest -q tests/test_hotel_concierge.py tests/test_document_ingestion.py
```

Build the React frontend:

```bash
cd frontend-react
npm run build
```

## Current project scope

This initial version is a working hotel-concierge demonstration with:

- Local Nepali ASR
- Text and voice input
- TTS output
- Hotel-document RAG
- Controlled out-of-domain responses
- Conversational booking drafts
- Explicit booking confirmation
- PostgreSQL booking persistence
- PostgreSQL support tickets
- Redis conversation state
- Dockerized React, FastAPI, PostgreSQL, Redis, and Qdrant services

Payment processing, live room inventory, external staff notification,
authentication, and real hotel integrations are outside the current
demonstration scope.

## License

See `LICENSE` if one is included in the repository.
