"""
API чата. Сейчас мок; позже сюда же подключим Groq.
"""
from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(
    title="Chatbot API",
    description="Мок-ответы; замена на Groq — в этом модуле.",
    version="0.1.0",
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=8000)


class ChatResponse(BaseModel):
    reply: str


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest) -> ChatResponse:
    text = body.message.strip()
    reply = (
        f"[mock] Получил сообщение ({len(text)} симв.). "
        "Позже здесь будет ответ от Groq."
    )
    return ChatResponse(reply=reply)
