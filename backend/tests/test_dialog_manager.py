from __future__ import annotations

import asyncio

import pytest
from sqlmodel import select, text

from app.db.database import get_db_session
from app.db.models import Error as DBError
from app.db.models import Message as DBMessage
from app.db.models import NewWord as DBNewWord
from app.db.models import Session as DBSessionModel
from app.dialog.manager import DialogManager, SessionNotFoundError
from app.evaluator.evaluator import (
    ErrorItem,
    EvaluationResult,
    NewWordItem,
    RadarScores,
)


class FakeLLM:
    """Tracks calls and returns deterministic replies."""
    def __init__(self) -> None:
        self.calls: list[list[dict]] = []

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        self.calls.append(list(messages))
        return f"reply-{len(self.calls)}"


class FakeEvaluator:
    """Deterministic evaluator stub."""

    async def evaluate(self, messages: list[dict]) -> EvaluationResult:
        return EvaluationResult(
            radar=RadarScores(vocabulary=60, grammar=50, fluency=70, comprehension=80),
            errors=[
                ErrorItem(
                    type="grammar",
                    original="I has",
                    correction="I have",
                    note="Глагол 'have' для I",
                ),
            ],
            new_words=[NewWordItem(word="sister", translation="сестра")],
            comment="Good job!",
        )


@pytest.fixture
def manager() -> DialogManager:
    from app.db.database import get_engine
    from app.db.models import SQLModel
    SQLModel.metadata.create_all(get_engine())
    _clear_db()
    yield DialogManager(llm=FakeLLM())
    _clear_db()


def _clear_db() -> None:
    try:
        with get_db_session() as db:
            db.exec(text("DELETE FROM error"))
            db.exec(text("DELETE FROM newword"))
            db.exec(text("DELETE FROM message"))
            db.exec(text("DELETE FROM session"))
            db.commit()
    except Exception:
        pass


# --- start_session ---

@pytest.mark.asyncio
async def test_start_session_returns_session_id_and_starter(manager: DialogManager) -> None:
    session_id, starter = await manager.start_session("ft_family")
    assert isinstance(session_id, str)
    assert len(session_id) > 10  # UUID
    assert starter == "reply-1"


@pytest.mark.asyncio
async def test_start_session_history_has_system_prompt_with_character(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    history = manager.get_history(session_id)
    assert len(history) == 3  # system + user Hello + assistant starter
    assert history[0]["role"] == "system"
    assert "Emma" in history[0]["content"]
    assert "My family" in history[0]["content"]


@pytest.mark.asyncio
async def test_start_session_role_play_uses_tom(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("rp_cafe")
    history = manager.get_history(session_id)
    assert "Tom" in history[0]["content"]
    assert "Café" in history[0]["content"]


@pytest.mark.asyncio
async def test_start_session_grammar_uses_grace_with_target(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("gr_past")
    history = manager.get_history(session_id)
    assert "Grace" in history[0]["content"]
    assert "Past Simple" in history[0]["content"]


@pytest.mark.asyncio
async def test_start_session_unknown_topic_raises(manager: DialogManager) -> None:
    with pytest.raises(SessionNotFoundError):
        await manager.start_session("nonexistent")


@pytest.mark.asyncio
async def test_start_session_persists_to_db(manager: DialogManager) -> None:
    session_id, starter = await manager.start_session("ft_family")

    with get_db_session() as db:
        session = db.exec(select(DBSessionModel).where(DBSessionModel.id == session_id)).first()
        assert session is not None
        assert session.topic_id == "ft_family"
        assert session.mode == "free_talk"
        assert session.character == "emma"

        messages = db.exec(select(DBMessage).where(DBMessage.session_id == session_id)).all()
        assert len(messages) == 2  # user Hello + assistant starter
        assert messages[0].role == "user"
        assert messages[0].content == "Hello!"
        assert messages[1].role == "assistant"
        assert messages[1].content == starter


# --- respond_text ---

@pytest.mark.asyncio
async def test_respond_text_adds_user_and_assistant(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    reply = await manager.respond_text(session_id, "I have a sister")
    assert reply == "reply-2"
    history = manager.get_history(session_id)
    assert history[3] == {"role": "user", "content": "I have a sister"}
    assert history[4] == {"role": "assistant", "content": "reply-2"}


@pytest.mark.asyncio
async def test_respond_text_persists_messages_to_db(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    await manager.respond_text(session_id, "I have a sister")

    with get_db_session() as db:
        messages = db.exec(select(DBMessage).where(DBMessage.session_id == session_id)).all()
        # 2 from start + 2 from respond = 4
        assert len(messages) == 4
        user_msgs = [m for m in messages if m.role == "user"]
        assert len(user_msgs) == 2  # Hello + I have a sister
        assert user_msgs[1].content == "I have a sister"


@pytest.mark.asyncio
async def test_respond_text_unknown_session_raises(manager: DialogManager) -> None:
    with pytest.raises(SessionNotFoundError):
        await manager.respond_text("nonexistent", "hello")


@pytest.mark.asyncio
async def test_respond_text_concurrent_serialize(manager: DialogManager) -> None:
    """Two concurrent requests to same session must serialize."""
    session_id, _ = await manager.start_session("ft_family")
    results = await asyncio.gather(
        manager.respond_text(session_id, "msg-A"),
        manager.respond_text(session_id, "msg-B"),
    )
    # reply-2 = first, reply-3 = second (serialized, not interleaved)
    assert results[0] == "reply-2"
    assert results[1] == "reply-3"
    history = manager.get_history(session_id)
    # History must be consistent: user, assistant, user, assistant
    assert history[3]["content"] == "msg-A"
    assert history[4]["content"] == "reply-2"
    assert history[5]["content"] == "msg-B"
    assert history[6]["content"] == "reply-3"


@pytest.mark.asyncio
async def test_respond_text_llm_failure_rolls_back(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")

    class FailingLLM:
        async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
            raise RuntimeError("LLM down")

    manager._llm = FailingLLM()
    with pytest.raises(RuntimeError):
        await manager.respond_text(session_id, "should-fail")
    history = manager.get_history(session_id)
    assert not any(m.get("content") == "should-fail" for m in history)


# --- wrap_up ---

@pytest.mark.asyncio
async def test_wrap_up_adds_goodbye(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    await manager.respond_text(session_id, "I have a sister")
    reply = await manager.wrap_up(session_id)
    assert reply == "reply-3"
    history = manager.get_history(session_id)
    # Last message should be the wrap-up reply
    assert history[-1]["role"] == "assistant"
    assert history[-1]["content"] == "reply-3"
    # Second-to-last should be the wrap-up system instruction
    assert history[-2]["role"] == "system"
    assert "ending soon" in history[-2]["content"].lower()


# --- load_from_db (session restore) ---

@pytest.mark.asyncio
async def test_load_session_from_db_restores_history(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    await manager.respond_text(session_id, "I have a sister")
    await manager.respond_text(session_id, "She is 20")

    # Simulate restart: clear in-memory
    manager._sessions.clear()
    manager._topics.clear()
    manager._locks.clear()
    manager._last_used.clear()

    # Next respond should load from DB
    reply = await manager.respond_text(session_id, "What is her name?")
    assert reply  # got a reply, session restored
    history = manager.get_history(session_id)
    # system + hello + starter + user1 + asst1 + user2 + asst2 + user3 + asst3
    assert len(history) == 9
    assert history[0]["role"] == "system"
    assert history[3]["content"] == "I have a sister"
    assert history[5]["content"] == "She is 20"
    assert history[7]["content"] == "What is her name?"


# --- end_session ---

@pytest.mark.asyncio
async def test_end_session_returns_evaluation_result(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    await manager.respond_text(session_id, "I have a sister")

    evaluator = FakeEvaluator()
    result = await manager.end_session(session_id, evaluator)

    assert result.radar.vocabulary == 60
    assert result.radar.grammar == 50
    assert len(result.errors) == 1
    assert result.errors[0].original == "I has"
    assert len(result.new_words) == 1
    assert result.new_words[0].word == "sister"
    assert result.comment == "Good job!"


@pytest.mark.asyncio
async def test_end_session_persists_result_to_db(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    await manager.respond_text(session_id, "I have a sister")

    evaluator = FakeEvaluator()
    await manager.end_session(session_id, evaluator)

    with get_db_session() as db:
        session = db.exec(select(DBSessionModel).where(DBSessionModel.id == session_id)).first()
        assert session is not None
        assert session.radar_json is not None
        assert session.comment == "Good job!"
        assert session.ended_at is not None
        assert session.duration_sec >= 0

        errors = db.exec(select(DBError).where(DBError.session_id == session_id)).all()
        assert len(errors) == 1
        assert errors[0].original == "I has"

        words = db.exec(select(DBNewWord).where(DBNewWord.session_id == session_id)).all()
        assert len(words) == 1
        assert words[0].word == "sister"


@pytest.mark.asyncio
async def test_end_session_is_idempotent(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    await manager.respond_text(session_id, "I have a sister")

    evaluator = FakeEvaluator()
    result1 = await manager.end_session(session_id, evaluator)
    ended_at_1 = _get_ended_at(session_id)

    result2 = await manager.end_session(session_id, evaluator)
    ended_at_2 = _get_ended_at(session_id)

    assert result1.radar.vocabulary == result2.radar.vocabulary
    assert result1.errors == result2.errors
    assert ended_at_1 == ended_at_2

    with get_db_session() as db:
        errors = db.exec(select(DBError).where(DBError.session_id == session_id)).all()
        words = db.exec(select(DBNewWord).where(DBNewWord.session_id == session_id)).all()
        assert len(errors) == 1
        assert len(words) == 1


@pytest.mark.asyncio
async def test_end_session_unknown_session_raises(manager: DialogManager) -> None:
    evaluator = FakeEvaluator()
    with pytest.raises(SessionNotFoundError):
        await manager.end_session("nonexistent", evaluator)


def _get_ended_at(session_id: str):
    with get_db_session() as db:
        session = db.exec(select(DBSessionModel).where(DBSessionModel.id == session_id)).first()
        return session.ended_at if session else None
