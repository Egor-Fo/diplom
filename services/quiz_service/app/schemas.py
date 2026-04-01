from typing import Literal

from pydantic import BaseModel, Field


class GenerateQuizRequest(BaseModel):
    text: str = Field(..., min_length=10, max_length=50_000)
    num_questions: int = Field(..., ge=1, le=30)
    difficulty: Literal["easy", "medium", "hard"]


class QAItem(BaseModel):
    question: str
    answer: str


class QuizResponse(BaseModel):
    questions: list[QAItem]
