from __future__ import annotations

import os

os.environ.setdefault("SKIP_ALEMBIC", "1")

import pytest
from fastapi.testclient import TestClient
from sqlmodel import select, text

from app.db.database import get_db_session
from app.db.models import Error as DBError
from app.db.models import Message as DBMessage
from app.db.models import NewWord as DBNewWord
from app.db.models import Session as DBSessionModel
from app.dialog.manager import DialogManager
from app.evaluator.evaluator import (
    ErrorItem,
    EvaluationResult,
    NewWordItem,
    RadarScores,
)
from app.main import app


class FakeEvaluator:
    """Deterministic evaluator stub for tests."""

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


class FakeLLM:
    """Deterministic LLM stub for tests."""

    async def chat(self, messages: list[dict], temperature: float = 0.7) -> str:
        # Echo context: if the user introduced a name earlier, reference it.
        for m in reversed(messages):
            if m.get("role") == "user":
                text = m["content"]
                if "name is" in text:
                    name = text.split("name is")[-1].strip().split()[0]
                    return f"Nice to meet you, {name}!"
                if "what is my name" in text.lower():
                    # Look back through history for an earlier name.
                    for h in messages:
                        if h.get("role") == "user" and "name is" in h.get("content", ""):
                            earlier = h["content"].split("name is")[-1].strip().split()[0]
                            return f"Your name is {earlier}."
        return "Hello! Nice to meet you."

    async def close(self) -> None:
        pass


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        # Set fakes AFTER the lifespan (entered by TestClient) has created the
        # real components; otherwise lifespan overwrites these with the real
        # OllamaClient/Evaluator and tests hit the network (503 in CI).
        app.state.llm = FakeLLM()
        app.state.dialog = DialogManager(llm=app.state.llm)
        app.state.evaluator = FakeEvaluator()
        _clear_db()
        yield c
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
        # Tables may not exist during early setup; lifespan will create them.
        pass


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


def test_api_dialog_voice_rejects_oversized_audio(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]

    oversized = b"\x00" * (10 * 1024 * 1024 + 1)
    resp = client.post(
        "/api/dialog/voice",
        data={"session_id": session_id},
        files={"audio": ("audio.webm", oversized, "audio/webm")},
    )
    assert resp.status_code == 413
    assert "too large" in resp.json()["detail"].lower()


# --- Dialog end API ---

def test_api_dialog_end_returns_evaluation(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]
    client.post("/api/dialog/message", json={"session_id": session_id, "text": "I has a sister"})

    resp = client.post("/api/dialog/end", json={"session_id": session_id})
    assert resp.status_code == 200
    data = resp.json()
    assert "radar" in data
    assert all(k in data["radar"] for k in ("vocabulary", "grammar", "fluency", "comprehension"))
    assert "errors" in data
    assert isinstance(data["errors"], list)
    assert "new_words" in data
    assert isinstance(data["new_words"], list)
    assert "comment" in data
    assert data["comment"]


def test_api_dialog_end_persists_to_db(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]
    client.post("/api/dialog/message", json={"session_id": session_id, "text": "I has a sister"})

    resp = client.post("/api/dialog/end", json={"session_id": session_id})
    assert resp.status_code == 200
    result = resp.json()

    with get_db_session() as db:
        session = db.exec(select(DBSessionModel).where(DBSessionModel.id == session_id)).first()
        assert session is not None
        assert session.radar_json is not None
        assert session.comment == result["comment"]
        assert session.ended_at is not None
        assert session.duration_sec >= 0

        errors = db.exec(select(DBError).where(DBError.session_id == session_id)).all()
        assert len(errors) == len(result["errors"])

        words = db.exec(select(DBNewWord).where(DBNewWord.session_id == session_id)).all()
        assert len(words) == len(result["new_words"])


def test_api_dialog_end_is_idempotent(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]
    client.post("/api/dialog/message", json={"session_id": session_id, "text": "I has a sister"})

    r1 = client.post("/api/dialog/end", json={"session_id": session_id})
    r2 = client.post("/api/dialog/end", json={"session_id": session_id})

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["radar"] == r2.json()["radar"]

    with get_db_session() as db:
        errors = db.exec(select(DBError).where(DBError.session_id == session_id)).all()
        words = db.exec(select(DBNewWord).where(DBNewWord.session_id == session_id)).all()
        assert len(errors) == 1
        assert len(words) == 1


def test_api_dialog_end_unknown_session_returns_404(client: TestClient) -> None:
    resp = client.post("/api/dialog/end", json={"session_id": "nonexistent"})
    assert resp.status_code == 404
    assert "detail" in resp.json()


# --- Stats API ---

def test_api_stats_summary_structure(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]
    client.post("/api/dialog/message", json={"session_id": session_id, "text": "I has a sister"})
    client.post("/api/dialog/end", json={"session_id": session_id})

    resp = client.get("/api/stats/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_sessions" in data
    assert "total_minutes" in data
    assert "avg_overall" in data
    assert "avg_duration_sec" in data
    assert "last_session_at" in data
    assert "avg_radar" in data
    assert "progress" in data
    assert isinstance(data["progress"], list)
    if data["avg_overall"] is not None:
        assert 0 <= data["avg_overall"] <= 100


def test_api_stats_summary_empty(client: TestClient) -> None:
    resp = client.get("/api/stats/summary")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_sessions"] == 0
    assert data["avg_overall"] is None
    assert data["progress"] == []


# --- Sessions list improvements ---

def test_api_sessions_list_includes_topic_title(client: TestClient) -> None:
    client.post("/api/dialog/start", json={"topic_id": "ft_family"})

    resp = client.get("/api/sessions")
    assert resp.status_code == 200
    sessions = resp.json()
    assert len(sessions) >= 1
    assert sessions[0]["topic_title_ru"] == "Моя семья"


def test_api_sessions_limit_validation(client: TestClient) -> None:
    resp = client.get("/api/sessions?limit=200")
    assert resp.status_code == 200

    resp = client.get("/api/sessions?limit=0")
    assert resp.status_code == 422

    resp = client.get("/api/sessions?limit=201")
    assert resp.status_code == 422


# --- Sessions detail with errors/words ---

def test_api_session_detail_includes_evaluation(client: TestClient) -> None:
    start = client.post("/api/dialog/start", json={"topic_id": "ft_family"})
    session_id = start.json()["session_id"]
    client.post("/api/dialog/message", json={"session_id": session_id, "text": "I has a sister"})
    client.post("/api/dialog/end", json={"session_id": session_id})

    resp = client.get(f"/api/sessions/{session_id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["session"]["radar"] is not None
    assert "errors" in data
    assert "new_words" in data
    assert len(data["errors"]) >= 1
    assert data["errors"][0]["type"]
    assert data["errors"][0]["original"]
    assert data["errors"][0]["correction"]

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
