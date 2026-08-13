from __future__ import annotations

import json
import logging

from pydantic import BaseModel, ValidationError

from app.evaluator.prompts import EVALUATOR_SYSTEM_PROMPT, build_evaluator_user_prompt
from app.llm.client import LLMError, OllamaClient

logger = logging.getLogger("ai-tutor.evaluator")


class RadarScores(BaseModel):
    vocabulary: int
    grammar: int
    fluency: int
    comprehension: int


class ErrorItem(BaseModel):
    type: str
    original: str
    correction: str
    note: str


class NewWordItem(BaseModel):
    word: str
    translation: str


class EvaluationResult(BaseModel):
    radar: RadarScores
    errors: list[ErrorItem] = []
    new_words: list[NewWordItem] = []
    comment: str = ""


class Evaluator:
    def __init__(self, llm: OllamaClient, max_retries: int = 1) -> None:
        self._llm = llm
        self._max_retries = max_retries

    async def evaluate(self, messages: list[dict]) -> EvaluationResult:
        user_messages = [m for m in messages if m["role"] == "user"]
        if not user_messages:
            return EvaluationResult(
                radar=RadarScores(vocabulary=0, grammar=0, fluency=0, comprehension=0),
                errors=[],
                new_words=[],
                comment="Недостаточно сообщений для оценки.",
            )

        user_prompt = build_evaluator_user_prompt(messages)
        llm_messages = [
            {"role": "system", "content": EVALUATOR_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        for attempt in range(self._max_retries + 1):
            try:
                raw = await self._llm.chat(llm_messages, temperature=0.3)
            except LLMError:
                raise

            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                logger.warning("[evaluator] attempt %d: invalid JSON: %s", attempt, raw[:200])
                if attempt == self._max_retries:
                    return EvaluationResult(
                        radar=RadarScores(vocabulary=50, grammar=50, fluency=50, comprehension=50),
                        errors=[],
                        new_words=[],
                        comment="Не удалось оценить диалог. Попробуйте ещё раз.",
                    )
                continue

            try:
                result = EvaluationResult(**data)
            except ValidationError as exc:
                logger.warning("[evaluator] attempt %d: validation error: %s", attempt, exc)
                if attempt == self._max_retries:
                    return EvaluationResult(
                        radar=RadarScores(vocabulary=50, grammar=50, fluency=50, comprehension=50),
                        errors=[],
                        new_words=[],
                        comment="Не удалось оценить диалог. Попробуйте ещё раз.",
                    )
                continue

            return self._deduplicate_errors(result)

        # unreachable
        return EvaluationResult(
            radar=RadarScores(vocabulary=50, grammar=50, fluency=50, comprehension=50),
            errors=[],
            new_words=[],
            comment="Не удалось оценить диалог.",
        )

    def _deduplicate_errors(self, result: EvaluationResult) -> EvaluationResult:
        seen: set[tuple[str, str]] = set()
        unique: list[ErrorItem] = []
        for e in result.errors:
            key = (e.original, e.correction)
            if key not in seen:
                seen.add(key)
                unique.append(e)
        result.errors = unique
        return result
