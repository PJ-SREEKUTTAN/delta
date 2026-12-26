"""Request and response schemas (all API input is validated here)."""
from typing import List, Literal

from pydantic import BaseModel, Field, field_validator

from backend.config import settings


class HistoryItem(BaseModel):
    role: Literal["user", "model"]
    text: str = Field(..., max_length=20000)


class ChatRequest(BaseModel):
    message: str = Field(..., max_length=settings.max_message_chars)
    history: List[HistoryItem] = Field(default_factory=list, max_length=200)

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty.")
        return value


class Source(BaseModel):
    n: int
    title: str
    url: str = ""


class ChatResponse(BaseModel):
    reply: str
    sources: List[Source] = Field(default_factory=list)
