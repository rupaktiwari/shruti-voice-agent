# app/agents/state.py
from typing import TypedDict, Literal, Optional

class ShrutiState(TypedDict):
    transcript: str
    thread_id: str
    document_id: Optional[int]
    route: Optional[Literal["document", "general"]]
    answer: Optional[str]