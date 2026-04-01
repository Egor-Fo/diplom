from __future__ import annotations

import json
import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.llm_client import LLMConfigError, chat_completion
from app.schemas import GenerateQuizRequest, QAItem, QuizResponse
from app.utils import (
    SYSTEM_PROMPT,
    build_user_prompt,
    filter_questions,
    parse_quiz_payload,
)

logger = logging.getLogger(__name__)

app = FastAPI(title="Quiz Generation Service", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "quiz"}


@app.post("/generate-quiz", response_model=QuizResponse)
async def generate_quiz(body: GenerateQuizRequest) -> QuizResponse:
    user_prompt = build_user_prompt(
        text=body.text,
        num_questions=body.num_questions,
        difficulty=body.difficulty,
    )

    try:
        raw = await chat_completion(system=SYSTEM_PROMPT, user=user_prompt)
    except LLMConfigError as e:
        logger.warning("config: %s", e)
        raise HTTPException(
            status_code=500,
            detail={"error": "configuration", "message": str(e)},
        ) from e
    except Exception as e:
        logger.exception("LLM request failed")
        raise HTTPException(
            status_code=500,
            detail={"error": "llm_error", "message": str(e)},
        ) from e

    data: dict | None = None
    try:
        data = parse_quiz_payload(raw)
    except (json.JSONDecodeError, ValueError) as e1:
        fix_user = (
            user_prompt
            + "\n\nYour previous output was not valid JSON. "
            "Reply again with ONLY valid JSON matching the schema. No markdown."
        )
        try:
            raw2 = await chat_completion(system=SYSTEM_PROMPT, user=fix_user)
        except Exception as e:
            raise HTTPException(
                status_code=500,
                detail={"error": "llm_error", "message": str(e)},
            ) from e
        try:
            data = parse_quiz_payload(raw2)
        except (json.JSONDecodeError, ValueError) as e2:
            raise HTTPException(
                status_code=422,
                detail={
                    "error": "invalid_json",
                    "message": str(e2),
                },
            ) from e2

    raw_list = data.get("questions", [])
    if not isinstance(raw_list, list):
        raise HTTPException(
            status_code=422,
            detail={"error": "invalid_json", "message": "'questions' must be a list"},
        )

    filtered = filter_questions([x for x in raw_list if isinstance(x, dict)])
    return QuizResponse(questions=[QAItem(**x) for x in filtered])
