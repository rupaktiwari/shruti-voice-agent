from app.services.llm_service import llm
from app.core.logging_config import get_logger
from app.services.conversation_log_service import conversation_log
from app.services.rag_service import rag_service

logger = get_logger(__name__)

class OrchestratorService:
    def __init__(self):
        logger.info("Orchestrator ready.")

    def respond(
        self,
        transcript: str,
        thread_id: str,
        mode: str = "smart",
        document_id: int | None = None,
    ) -> dict:
        history = conversation_log.get_thread_messages(thread_id)
        history_text = "\n".join(
            f"{turn['role']}: {turn['content']}"
            for turn in history[-12:]
        )

        citations = []
        if mode != "general" and document_id is not None:
            citations = rag_service.retrieve(transcript, document_id, k=5)
            if citations:
                context = "\n\n".join(
                    f"[{item['filename']} chunk {item['chunk_index']}]\n{item['text']}"
                    for item in citations
                )
                prompt = (
                    "You are Shruti, a helpful Nepali voice assistant. "
                    "Answer in Nepali using only the provided document context. "
                    "If the document does not contain the answer, say that clearly.\n\n"
                    f"Conversation history:\n{history_text}\n\n"
                    f"Document context:\n{context}\n\n"
                    f"User: {transcript}\nAssistant:"
                )
                route = "document"
            else:
                prompt = (
                    "You are Shruti, a helpful Nepali voice assistant. "
                    "The user selected a document, but no relevant context was retrieved. "
                    "Say that you could not find an answer in the document and do not invent facts.\n\n"
                    f"Conversation history:\n{history_text}\n\n"
                    f"User: {transcript}\nAssistant:"
                )
                route = "document"
        else:
            prompt = (
                "You are Shruti, a helpful Nepali voice assistant. "
                "Answer naturally and clearly in Nepali.\n\n"
                f"Conversation history:\n{history_text}\n\n"
                f"User: {transcript}\nAssistant:"
            )
            route = "general"

        answer = llm.invoke(prompt).content.strip()
        return {"answer": answer, "route": route, "citations": citations}

orchestrator = OrchestratorService()
