from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"] = "user"
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    locale: Literal["es", "en"] = "es"


class ChatResponse(BaseModel):
    reply: str
    provider: str | None = None


class VoiceResponse(BaseModel):
    transcript: str | None = None
    reply: str
