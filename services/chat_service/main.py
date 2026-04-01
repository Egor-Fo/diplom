"""
Микросервис чатов: несколько чатов на пользователя, сообщения, вызов GPT-сервиса.
"""
from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated

import httpx
import jwt
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker, Session

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-jwt-secret-change-me")
JWT_ALGO = "HS256"
GPT_SERVICE_URL = os.environ.get("GPT_SERVICE_URL", "http://127.0.0.1:8003").rstrip("/")

from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
_default_db = f"sqlite:///{DATA_DIR / 'chat.db'}"
DATABASE_URL = os.environ.get("CHAT_DATABASE_URL", _default_db)

_engine_kw: dict = {}
if DATABASE_URL.startswith("sqlite"):
    _engine_kw["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **_engine_kw)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class Chat(Base):
    __tablename__ = "chats"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    title: Mapped[str] = mapped_column(String(255), default="Новый чат")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    messages: Mapped[list["Message"]] = relationship(
        "Message",
        back_populates="chat",
        cascade="all, delete-orphan",
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    chat_id: Mapped[str] = mapped_column(String(36), ForeignKey("chats.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    chat: Mapped["Chat"] = relationship("Chat", back_populates="messages")


def get_db() -> Session:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user_id(authorization: Annotated[str | None, Header()] = None) -> int:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Нужен Bearer-токен")
    token = authorization[7:].strip()
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGO])
        return int(payload["sub"])
    except Exception:
        raise HTTPException(status_code=401, detail="Недействительный токен") from None


UserId = Annotated[int, Depends(get_current_user_id)]


class ChatCreate(BaseModel):
    title: str | None = Field(None, max_length=255)


class ChatOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    role: str
    content: str
    created_at: datetime


class ChatDetailOut(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut]


class PostMessageBody(BaseModel):
    content: str = Field(..., min_length=1, max_length=8000)


class PostMessageResponse(BaseModel):
    reply: str
    user_message: MessageOut
    assistant_message: MessageOut


def _chat_to_out(c: Chat) -> ChatOut:
    return ChatOut(
        id=c.id,
        title=c.title,
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


def _msg_to_out(m: Message) -> MessageOut:
    return MessageOut(id=m.id, role=m.role, content=m.content, created_at=m.created_at)


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="Chat Service", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "chat"}


@app.get("/chats", response_model=list[ChatOut])
def list_chats(user_id: UserId, db: Session = Depends(get_db)) -> list[ChatOut]:
    rows = db.query(Chat).filter(Chat.user_id == user_id).order_by(Chat.updated_at.desc()).all()
    return [_chat_to_out(c) for c in rows]


@app.post("/chats", response_model=ChatOut)
def create_chat(
    body: ChatCreate,
    user_id: UserId,
    db: Session = Depends(get_db),
) -> ChatOut:
    cid = str(uuid.uuid4())
    title = (body.title or "Новый чат").strip() or "Новый чат"
    now = datetime.now(timezone.utc)
    c = Chat(id=cid, user_id=user_id, title=title[:255], created_at=now, updated_at=now)
    db.add(c)
    db.commit()
    db.refresh(c)
    return _chat_to_out(c)


@app.get("/chats/{chat_id}", response_model=ChatDetailOut)
def get_chat(chat_id: str, user_id: UserId, db: Session = Depends(get_db)) -> ChatDetailOut:
    c = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Чат не найден")
    msgs = db.query(Message).filter(Message.chat_id == chat_id).order_by(Message.created_at.asc()).all()
    return ChatDetailOut(
        id=c.id,
        title=c.title,
        created_at=c.created_at,
        updated_at=c.updated_at,
        messages=[_msg_to_out(m) for m in msgs],
    )


@app.delete("/chats/{chat_id}", status_code=204)
def delete_chat(chat_id: str, user_id: UserId, db: Session = Depends(get_db)) -> None:
    c = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Чат не найден")
    db.delete(c)
    db.commit()


@app.post("/chats/{chat_id}/messages", response_model=PostMessageResponse)
def post_message(
    chat_id: str,
    body: PostMessageBody,
    user_id: UserId,
    db: Session = Depends(get_db),
) -> PostMessageResponse:
    c = db.query(Chat).filter(Chat.id == chat_id, Chat.user_id == user_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Чат не найден")

    now = datetime.now(timezone.utc)
    um = Message(
        id=str(uuid.uuid4()),
        chat_id=chat_id,
        role="user",
        content=body.content.strip(),
        created_at=now,
    )
    db.add(um)
    db.flush()

    history = db.query(Message).filter(Message.chat_id == chat_id).order_by(Message.created_at.asc()).all()
    payload_messages = [{"role": m.role, "content": m.content} for m in history]

    try:
        with httpx.Client(timeout=60.0) as client:
            r = client.post(
                f"{GPT_SERVICE_URL}/v1/complete",
                json={"messages": payload_messages},
            )
            r.raise_for_status()
            reply = r.json().get("reply", "")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=502, detail=f"GPT-сервис недоступен: {e}") from e

    am = Message(
        id=str(uuid.uuid4()),
        chat_id=chat_id,
        role="assistant",
        content=reply,
        created_at=datetime.now(timezone.utc),
    )
    db.add(am)
    c.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(um)
    db.refresh(am)

    return PostMessageResponse(
        reply=reply,
        user_message=_msg_to_out(um),
        assistant_message=_msg_to_out(am),
    )
