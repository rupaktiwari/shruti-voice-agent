import json

import redis

from app.core.logging_config import get_logger
from app.core.settings import settings

logger = get_logger(__name__)


class ConversationLogService:
    HISTORY_TTL_SECONDS = 24 * 60 * 60
    THREAD_INDEX = "shruti:conversation_threads"

    def __init__(self):
        self.redis = redis.from_url(settings.redis_url, decode_responses=True)

    def _history_key(self, thread_id: str) -> str:
        return f"shruti:conversation:{thread_id}"

    def log_message(
        self,
        thread_id: str,
        role: str,
        content: str,
        route: str | None = None,
        citations: list[dict] | None = None,
    ) -> None:
        history = self.get_thread_messages(thread_id)
        turn = {"role": role, "content": content, "route": route}
        if citations:
            turn["citations"] = citations
        history.append(turn)
        self.redis.set(
            self._history_key(thread_id),
            json.dumps(history),
            ex=self.HISTORY_TTL_SECONDS,
        )
        if role == "user":
            updated_at = self.redis.time()[0]
            self.redis.zadd(self.THREAD_INDEX, {thread_id: updated_at})

    def list_threads(self) -> list[dict]:
        threads = []
        for thread_id in self.redis.zrevrange(self.THREAD_INDEX, 0, -1):
            history = self.get_thread_messages(thread_id)
            if not history:
                self.redis.zrem(self.THREAD_INDEX, thread_id)
                continue
            title = next(
                (turn["content"] for turn in history if turn["role"] == "user"),
                "New conversation",
            )
            threads.append({
                "thread_id": thread_id,
                "title": title[:80],
                "updated_at": self.redis.zscore(self.THREAD_INDEX, thread_id),
            })
        return threads

    def get_thread_messages(self, thread_id: str) -> list[dict]:
        raw = self.redis.get(self._history_key(thread_id))
        return json.loads(raw) if raw else []

    def get_booking_draft(self, thread_id: str) -> dict | None:
        raw = self.redis.get(f"shruti:booking_draft:{thread_id}")
        return json.loads(raw) if raw else None

    def set_booking_draft(self, thread_id: str, draft: dict) -> None:
        self.redis.set(
            f"shruti:booking_draft:{thread_id}",
            json.dumps(draft),
            ex=self.HISTORY_TTL_SECONDS,
        )

    def clear_booking_draft(self, thread_id: str) -> None:
        self.redis.delete(f"shruti:booking_draft:{thread_id}")


conversation_log = ConversationLogService()
