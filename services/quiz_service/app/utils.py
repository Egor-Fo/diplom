from __future__ import annotations

import json
import re
from typing import Any

SYSTEM_PROMPT = """You are an educational quiz generation assistant.

Your task is to generate high-quality short-answer quiz questions from a given text.

Rules:
- Answers must be 1–3 words OR a number OR a date OR a short entity.
- Questions must be clear and unambiguous.
- Do not generate yes/no questions.
- Do not require external knowledge.
- Avoid copying text directly.
- Avoid duplicate questions.

Return ONLY valid JSON:

{
  "questions": [
    {
      "question": "string",
      "answer": "string"
    }
  ]
}

No markdown.
No explanations.
"""


def build_user_prompt(*, text: str, num_questions: int, difficulty: str) -> str:
    return (
        f"Generate exactly {num_questions} quiz questions from the following text.\n\n"
        f"Difficulty: {difficulty}\n\n"
        "Source text:\n---\n"
        f"{text.strip()}\n"
        "---\n\n"
        "Return ONLY the JSON object with a \"questions\" array as specified."
    )


def _word_count(s: str) -> int:
    return len(re.findall(r"\S+", s.strip()))


def is_valid_qa(item: dict[str, Any]) -> bool:
    q = str(item.get("question", "")).strip()
    a = str(item.get("answer", "")).strip()
    if not q or not a:
        return False
    if not q.endswith("?"):
        return False
    if _word_count(q) > 20:
        return False
    if _word_count(a) > 3:
        return False
    if a.lower() in q.lower():
        return False
    return True


def strip_json_fences(raw: str) -> str:
    s = raw.strip()
    if not s.startswith("```"):
        return s
    lines = s.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def parse_quiz_payload(raw: str) -> dict[str, Any]:
    """Parse model output to a dict with key 'questions' (list). Raises ValueError on failure."""
    cleaned = strip_json_fences(raw)
    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("root must be an object")
    qs = data.get("questions")
    if not isinstance(qs, list):
        raise ValueError("missing or invalid 'questions' array")
    return data


def filter_questions(items: list[dict[str, Any]]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for it in items:
        if not isinstance(it, dict):
            continue
        if not is_valid_qa(it):
            continue
        q = str(it["question"]).strip()
        key = q.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append({"question": q, "answer": str(it["answer"]).strip()})
    return out
