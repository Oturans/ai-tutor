from __future__ import annotations

import json

import pytest

from app.evaluator.evaluator import (
    ErrorItem,
    EvaluationResult,
    Evaluator,
    NewWordItem,
    RadarScores,
)
from app.llm.client import LLMError


class FakeLLM:
    def __init__(self, replies: list[str] | None = None) -> None:
        self.calls: list[list[dict]] = []
        self.replies = replies or []
        self._index = 0

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        self.calls.append(list(messages))
        reply = self.replies[self._index] if self._index < len(self.replies) else '{"radar":{"vocabulary":50,"grammar":50,"fluency":50,"comprehension":50},"errors":[],"new_words":[],"comment":"OK"}'
        self._index += 1
        return reply


@pytest.fixture
def evaluator() -> Evaluator:
    default = EvaluationResult(
        radar=RadarScores(vocabulary=60, grammar=55, fluency=70, comprehension=65),
        errors=[ErrorItem(type="grammar", original="I has", correction="I have", note="note")],
        new_words=[NewWordItem(word="sister", translation="сестра")],
        comment="Good job!",
    )
    return Evaluator(llm=FakeLLM([json.dumps(default.model_dump())]))


# --- evaluate ---

@pytest.mark.asyncio
async def test_evaluate_no_user_messages_returns_zero_scores():
    llm = FakeLLM()
    ev = Evaluator(llm=llm)
    result = await ev.evaluate([{"role": "system", "content": "prompt"}])
    assert result.radar.vocabulary == 0
    assert result.radar.grammar == 0
    assert result.radar.fluency == 0
    assert result.radar.comprehension == 0
    assert result.errors == []
    assert result.new_words == []


@pytest.mark.asyncio
async def test_evaluate_parses_valid_json(evaluator: Evaluator) -> None:
    messages = [
        {"role": "system", "content": "prompt"},
        {"role": "user", "content": "I has a sister."},
    ]
    result = await evaluator.evaluate(messages)
    assert result.radar.vocabulary == 60
    assert result.errors[0].original == "I has"
    assert result.new_words[0].word == "sister"
    assert result.comment == "Good job!"


@pytest.mark.asyncio
async def test_evaluate_deduplicates_errors():
    data = {
        "radar": {"vocabulary": 50, "grammar": 50, "fluency": 50, "comprehension": 50},
        "errors": [
            {"type": "grammar", "original": "I has", "correction": "I have", "note": "n1"},
            {"type": "grammar", "original": "I has", "correction": "I have", "note": "n2"},
        ],
        "new_words": [],
        "comment": "c",
    }
    ev = Evaluator(llm=FakeLLM([json.dumps(data)]))
    result = await ev.evaluate([{"role": "user", "content": "x"}])
    assert len(result.errors) == 1


@pytest.mark.asyncio
async def test_evaluate_fallback_on_invalid_json():
    ev = Evaluator(llm=FakeLLM(["not-json"]), max_retries=0)
    result = await ev.evaluate([{"role": "user", "content": "x"}])
    assert result.radar.vocabulary == 50
    assert result.errors == []
    assert "Не удалось" in result.comment or "could not" in result.comment.lower()


@pytest.mark.asyncio
async def test_evaluate_fallback_on_validation_error():
    bad = '{"radar": {"vocabulary": "bad"}, "errors": [], "new_words": [], "comment": ""}'
    ev = Evaluator(llm=FakeLLM([bad]))
    result = await ev.evaluate([{"role": "user", "content": "x"}])
    assert result.radar.vocabulary == 50


@pytest.mark.asyncio
async def test_evaluate_llm_error_propagates():
    class FailingLLM:
        async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
            raise LLMError("boom")

    ev = Evaluator(llm=FailingLLM())
    with pytest.raises(LLMError):
        await ev.evaluate([{"role": "user", "content": "x"}])
