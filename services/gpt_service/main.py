"""
Микросервис LLM (мок). Позже заменить тело /v1/complete на вызов реального API.
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from typing import Literal

from pydantic import BaseModel, Field

app = FastAPI(title="GPT Service (mock)", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MessageItem(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str = Field(..., min_length=1, max_length=32000)


class CompleteRequest(BaseModel):
    """Запрос на генерацию ответа (как у типичного chat completions)."""
    messages: list[MessageItem] = Field(..., min_length=1)


class CompleteResponse(BaseModel):
    reply: str
    model: str = "mock-llm"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "gpt"}


@app.post("/v1/complete", response_model=CompleteResponse)
def complete(body: CompleteRequest) -> CompleteResponse:
    last = body.messages[-1].content.strip()
    n = len(body.messages)
    reply = (
        f"[mock LLM] Получено сообщений в контексте: {n}. "
        f"Последняя реплика ({len(last)} симв.): «{last[:200]}{'…' if len(last) > 200 else ''}». "
        "Подключите реальный API LLM в этом сервисе."
    )
    return CompleteResponse(reply=reply)
