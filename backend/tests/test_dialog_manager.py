from __future__ import annotations

import asyncio

import pytest

from app.dialog.manager import DialogManager, MAX_HISTORY_MESSAGES


class FakeLLM:
    def __init__(self) -> None:
        self.calls: list[list[dict]] = []

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        self.calls.append(list(messages))
        return f"reply-{len(self.calls)}"


@pytest.fixture
def manager() -> DialogManager:
    return DialogManager(llm=FakeLLM(), topic="My family")


@pytest.mark.asyncio
async def test_start_session_creates_history_with_system_prompt(manager: DialogManager) -> None:
    manager.start_session("s1")
    history = manager.get_history("s1")
    assert len(history) == 1
    assert history[0]["role"] == "system"
    assert "Emma" in history[0]["content"]
    assert "My family" in history[0]["content"]


@pytest.mark.asyncio
async def test_respond_text_adds_user_and_assistant_messages(manager: DialogManager) -> None:
    reply = await manager.respond_text("s1", "I have a sister")
    assert reply == "reply-1"
    history = manager.get_history("s1")
    assert len(history) == 3
    assert history[0]["role"] == "system"
    assert history[1] == {"role": "user", "content": "I have a sister"}
    assert history[2] == {"role": "assistant", "content": "reply-1"}


@pytest.mark.asyncio
async def test_unknown_session_auto_starts(manager: DialogManager) -> None:
    assert not manager.has_session("new-session")
    reply = await manager.respond_text("new-session", "Hello")
    assert reply == "reply-1"
    assert manager.has_session("new-session")
    history = manager.get_history("new-session")
    assert history[0]["role"] == "system"


@pytest.mark.asyncio
async def test_history_truncation(manager: DialogManager) -> None:
    fake_llm = manager._llm
    for i in range(MAX_HISTORY_MESSAGES + 5):
        await manager.respond_text("s1", f"msg-{i}")

    last_call = fake_llm.calls[-1]
    sent_roles = [m["role"] for m in last_call]
    assert sent_roles[0] == "system"
    total_messages = len(last_call)
    assert total_messages <= MAX_HISTORY_MESSAGES + 1


@pytest.mark.asyncio
async def test_context_continuity(manager: DialogManager) -> None:
    await manager.respond_text("s1", "I have a sister")
    await manager.respond_text("s1", "She is 20")
    history = manager.get_history("s1")
    assert len(history) == 5
    assert history[1]["content"] == "I have a sister"
    assert history[3]["content"] == "She is 20"


@pytest.mark.asyncio
async def test_concurrent_requests_serialize(manager: DialogManager) -> None:
    """Two concurrent requests to same session must not corrupt history."""
    results = await asyncio.gather(
        manager.respond_text("s1", "msg-A"),
        manager.respond_text("s1", "msg-B"),
    )
    assert results[0] == "reply-1"
    assert results[1] == "reply-2"
    history = manager.get_history("s1")
    assert len(history) == 5
    assert history[1]["content"] == "msg-A"
    assert history[2]["content"] == "reply-1"
    assert history[3]["content"] == "msg-B"
    assert history[4]["content"] == "reply-2"


@pytest.mark.asyncio
async def test_llm_failure_rolls_back_user_message(manager: DialogManager) -> None:
    """If LLM fails, user message should be removed from history."""
    class FailingLLM:
        async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
            raise RuntimeError("LLM down")

    manager._llm = FailingLLM()
    with pytest.raises(RuntimeError):
        await manager.respond_text("s-fail", "should-fail")
    history = manager.get_history("s-fail")
    assert not any(m.get("content") == "should-fail" for m in history)