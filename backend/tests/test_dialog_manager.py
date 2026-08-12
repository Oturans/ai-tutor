from __future__ import annotations

import asyncio

import pytest

from app.catalog.topics import TOPICS, get_topic
from app.dialog.manager import DialogManager, MAX_HISTORY_MESSAGES


class FakeLLM:
    def __init__(self) -> None:
        self.calls: list[list[dict]] = []

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        self.calls.append(list(messages))
        return f"reply-{len(self.calls)}"


@pytest.fixture
def manager() -> DialogManager:
    return DialogManager(llm=FakeLLM())


# --- Catalog tests ---

def test_catalog_has_24_topics() -> None:
    assert len(TOPICS) == 24


def test_catalog_character_matches_mode() -> None:
    for t in TOPICS:
        if t.mode == "free_talk" or t.mode == "description":
            assert t.character == "emma"
        elif t.mode == "role_play":
            assert t.character == "tom"
        elif t.mode == "grammar":
            assert t.character == "grace"


def test_get_topic_returns_none_for_unknown() -> None:
    assert get_topic("nonexistent") is None


def test_grammar_topics_have_target_grammar() -> None:
    for t in TOPICS:
        if t.mode == "grammar":
            assert t.target_grammar is not None


# --- Dialog manager tests ---

@pytest.mark.asyncio
async def test_start_session_creates_session_and_starter(manager: DialogManager) -> None:
    session_id, starter = await manager.start_session("ft_family")
    assert session_id  # uuid
    assert starter == "reply-1"
    history = manager.get_history(session_id)
    assert len(history) == 3  # system + user "Hello!" + assistant
    assert history[0]["role"] == "system"
    assert "Emma" in history[0]["content"]


@pytest.mark.asyncio
async def test_start_session_unknown_topic_raises(manager: DialogManager) -> None:
    from app.dialog.manager import SessionNotFoundError
    with pytest.raises(SessionNotFoundError):
        await manager.start_session("nonexistent")


@pytest.mark.asyncio
async def test_respond_text_adds_messages(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    reply = await manager.respond_text(session_id, "I have a sister")
    assert reply == "reply-2"
    history = manager.get_history(session_id)
    assert len(history) == 5  # system + hello + starter + user + assistant
    assert history[3] == {"role": "user", "content": "I have a sister"}
    assert history[4] == {"role": "assistant", "content": "reply-2"}


@pytest.mark.asyncio
async def test_unknown_session_raises(manager: DialogManager) -> None:
    from app.dialog.manager import SessionNotFoundError
    with pytest.raises(SessionNotFoundError):
        await manager.respond_text("nonexistent-session", "Hello")


@pytest.mark.asyncio
async def test_concurrent_requests_serialize(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")
    results = await asyncio.gather(
        manager.respond_text(session_id, "msg-A"),
        manager.respond_text(session_id, "msg-B"),
    )
    assert results[0] == "reply-2"
    assert results[1] == "reply-3"
    history = manager.get_history(session_id)
    assert history[3]["content"] == "msg-A"
    assert history[4]["content"] == "reply-2"
    assert history[5]["content"] == "msg-B"
    assert history[6]["content"] == "reply-3"


@pytest.mark.asyncio
async def test_llm_failure_rolls_back_user_message(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("ft_family")

    class FailingLLM:
        async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
            raise RuntimeError("LLM down")

    manager._llm = FailingLLM()
    with pytest.raises(RuntimeError):
        await manager.respond_text(session_id, "should-fail")
    history = manager.get_history(session_id)
    assert not any(m.get("content") == "should-fail" for m in history)


@pytest.mark.asyncio
async def test_role_play_uses_tom(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("rp_cafe")
    history = manager.get_history(session_id)
    assert "Tom" in history[0]["content"]


@pytest.mark.asyncio
async def test_grammar_uses_grace(manager: DialogManager) -> None:
    session_id, _ = await manager.start_session("gr_past")
    history = manager.get_history(session_id)
    assert "Grace" in history[0]["content"]
    assert "Past Simple" in history[0]["content"]