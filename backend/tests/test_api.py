from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session as DBSession, select

from app.db.database import get_db_session
from app.db.models import Message as DBMessage
from app.db.models import Session as DBSessionModel
from app.main import app


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


# --- Catalog API ---

def test_api_catalog_returns_all_topics(client: TestClient) -> None:
    resp = client.get("/api/catalog")
    assert resp.status_code == 200
    topics = resp.json()["topics"]
    assert len(topics) == 24


def test_api_catalog_filters_by_mode(client: TestClient) -> None:
    resp = client.get("/api/catalog?mode=grammar")
    assert resp.status_code == 200
    topics = resp.json()["topics"]
    assert len(topics) == 6
    assert all(t["mode"] == "grammar" for t in topics)
    assert all(t["target_grammar"] is not None for t in topics)


def test_api_catalog_role_play_topics_have_tom(client: TestClient) -> None:
    resp = client.get("/api/catalog?mode=role_play")
    topics = resp.json()["topics"]
    assert all(t["character"] == "tom" for t in topics)


# --- Dialog start API ---

def test_api_dialog_start_creates_session(client: TestClient) -> None:
    resp = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    assert resp.status_code == 200
    data = resp.json()
    assert "session_id" in data
    assert data["session_id"]  # non-empty UUID
    assert data["starter"]  # LLM generated non-empty starter
    assert data["topic"]["id"] == "ft_family"
    assert data["topic"]["character"] == "emma"


def test_api_dialog_start_unknown_topic_returns_404(client: TestClient) -> None:
    resp = client.post("/api/dialog/start", json={"topic_id": "nonexistent"})
    assert resp.status_code == 404


def test_api_dialog_start_persists_to_db(client: TestClient) -> None:
    resp = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = resp.json()["session_id"]

    with get_db_session() as db:
        session = db.exec(select(DBSessionModel).where(DBSessionModel.id == session_id)).first()
        assert session is not None
        assert session.topic_id == "ft_family"
        assert session.mode == "free_talk"
        assert session.character == "emma"

        messages = db.exec(select(DBMessage).where(DBMessage.session_id == session_id)).all()
        # starter is persisted as assistant message + "Hello!" as user
        assert len(messages) >= 1
        assert any(m.role == "assistant" and m.content for m in messages)


# --- Dialog message API ---

def test_api_dialog_message_works_after_start(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]

    resp = client.post("/api/dialog/message", json={"session_id": session_id, "text": "I have a sister"})
    assert resp.status_code == 200
    assert resp.json()["session_id"] == session_id
    assert resp.json()["reply"]  # non-empty reply


def test_api_dialog_message_unknown_session_returns_404(client: TestClient) -> None:
    resp = client.post("/api/dialog/message", json={"session_id": "nonexistent", "text": "hello"})
    assert resp.status_code == 404


def test_api_dialog_message_persists_to_db(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]

    client.post("/api/dialog/message", json={"session_id": session_id, "text": "I have a sister"})

    with get_db_session() as db:
        messages = db.exec(
            select(DBMessage).where(DBMessage.session_id == session_id)
        ).all()
        user_msgs = [m for m in messages if m.role == "user" and m.content == "I have a sister"]
        assert len(user_msgs) == 1
        assistant_msgs = [m for m in messages if m.role == "assistant"]
        # starter + reply = 2 assistant messages
        assert len(assistant_msgs) >= 2


def test_api_dialog_context_continuity(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]

    r1 = client.post("/api/dialog/message", json={"session_id": session_id, "text": "My name is Ivan"})
    r2 = client.post("/api/dialog/message", json={"session_id": session_id, "text": "What is my name?"})

    assert r1.status_code == 200
    assert r2.status_code == 200
    reply2 = r2.json()["reply"].lower()
    # LLM should reference the name mentioned earlier
    assert "ivan" in reply2, f"Context lost — reply doesn't mention Ivan: {reply2}"


# --- Sessions API ---

def test_api_sessions_list(client: TestClient) -> None:
    client.post("/api/dialog/start", json={"topic_id": "ft_family"})

    resp = client.get("/api/sessions")
    assert resp.status_code == 200
    sessions = resp.json()
    assert len(sessions) >= 1
    assert "id" in sessions[0]
    assert "topic_id" in sessions[0]


def test_api_session_detail(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]
    client.post("/api/dialog/message", json={"session_id": session_id, "text": "Hello"})

    resp = client.get(f"/api/sessions/{session_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["session"]["id"] == session_id
    assert data["topic"]["id"] == "ft_family"
    assert len(data["messages"]) >= 2  # starter + user message + maybe reply


def test_api_session_detail_not_found(client: TestClient) -> None:
    resp = client.get("/api/sessions/nonexistent-id")
    assert resp.status_code == 404
    assert "detail" in resp.json()


# --- Wrap-up API ---

def test_api_wrap_up_returns_reply(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]
    client.post("/api/dialog/message", json={"session_id": session_id, "text": "I have a big family with two sisters"})

    resp = client.post(
        "/api/dialog/wrap-up",
        data={"session_id": session_id},
    )
    assert resp.status_code == 200
    assert "reply" in resp.json()


def test_api_wrap_up_unknown_session_returns_404(client: TestClient) -> None:
    resp = client.post("/api/dialog/wrap-up", data={"session_id": "nonexistent"})
    assert resp.status_code == 404