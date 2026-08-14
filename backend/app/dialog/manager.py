from __future__ import annotations

import asyncio
import json
import time
import uuid
from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy import delete
from sqlmodel import select

from app.catalog.topics import Topic, get_topic
from app.db.database import get_db_session
from app.db.models import Error as DBError
from app.db.models import Message as DBMessage
from app.db.models import NewWord as DBNewWord
from app.db.models import Session as DBSession
from app.evaluator.evaluator import (
    ErrorItem,
    EvaluationResult,
    Evaluator,
    NewWordItem,
    RadarScores,
)
from app.llm.client import OllamaClient
from app.llm.prompts import WRAP_UP_INSTRUCTION, build_system_prompt

MAX_HISTORY_MESSAGES = 20
MAX_SESSIONS = 100
SESSION_TTL_SEC = 3600


class SessionNotFoundError(Exception):
    pass


class DialogManager:
    def __init__(self, llm: OllamaClient) -> None:
        self._llm = llm
        self._sessions: dict[str, list[dict]] = {}
        self._topics: dict[str, Topic] = {}
        self._last_used: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def start_session(self, topic_id: str, session_id: str | None = None) -> tuple[str, str]:
        topic = get_topic(topic_id)
        if topic is None:
            raise SessionNotFoundError(f"Topic not found: {topic_id}")

        session_id = session_id or str(uuid.uuid4())
        system_prompt = build_system_prompt(
            character=topic.character,
            mode=topic.mode,
            topic_en=topic_en_title(topic),
            target_grammar=topic.target_grammar,
        )
        self._sessions[session_id] = [
            {"role": "system", "content": system_prompt}
        ]
        self._topics[session_id] = topic
        self._last_used[session_id] = time.monotonic()
        self._locks[session_id] = asyncio.Lock()

        self._save_session_to_db(session_id, topic)

        starter = await self._llm.chat(
            self._sessions[session_id] + [{"role": "user", "content": "Hello!"}]
        )
        self._sessions[session_id].append({"role": "user", "content": "Hello!"})
        self._sessions[session_id].append({"role": "assistant", "content": starter})
        self._save_message_to_db(session_id, "user", "Hello!")
        self._save_message_to_db(session_id, "assistant", starter)

        return session_id, starter

    def _save_session_to_db(self, session_id: str, topic: Topic) -> None:
        with get_db_session() as db:
            db.add(DBSession(
                id=session_id,
                topic_id=topic.id,
                mode=topic.mode,
                character=topic.character,
            ))
            db.commit()

    def _save_message_to_db(self, session_id: str, role: str, content: str) -> None:
        with get_db_session() as db:
            db.add(DBMessage(session_id=session_id, role=role, content=content))
            db.commit()

    def _load_from_db(self, session_id: str) -> bool:
        with get_db_session() as db:
            from sqlmodel import select

            session = db.exec(select(DBSession).where(DBSession.id == session_id)).first()
            if session is None:
                return False

            topic = get_topic(session.topic_id)
            if topic is None:
                return False

            messages = db.exec(
                select(DBMessage).where(DBMessage.session_id == session_id)
            ).all()

            system_prompt = build_system_prompt(
                character=topic.character,
                mode=topic.mode,
                topic_en=topic_en_title(topic),
                target_grammar=topic.target_grammar,
            )
            self._sessions[session_id] = [{"role": "system", "content": system_prompt}]
            self._topics[session_id] = topic
            self._locks[session_id] = asyncio.Lock()
            self._last_used[session_id] = time.monotonic()

            for msg in messages:
                self._sessions[session_id].append({"role": msg.role, "content": msg.content})

            return True

    def _ensure_session(self, session_id: str) -> asyncio.Lock:
        if session_id not in self._sessions:
            if not self._load_from_db(session_id):
                raise SessionNotFoundError(f"Session not found: {session_id}")
        self._last_used[session_id] = time.monotonic()
        self._cleanup()
        return self._locks[session_id]

    def _cleanup(self) -> None:
        now = time.monotonic()
        expired = [sid for sid, ts in self._last_used.items() if now - ts > SESSION_TTL_SEC]
        for sid in expired:
            self._sessions.pop(sid, None)
            self._last_used.pop(sid, None)
            self._locks.pop(sid, None)
            self._topics.pop(sid, None)
        if len(self._sessions) > MAX_SESSIONS:
            sorted_sids = sorted(self._last_used, key=lambda s: self._last_used[s])
            for sid in sorted_sids[: len(self._sessions) - MAX_SESSIONS]:
                self._sessions.pop(sid, None)
                self._last_used.pop(sid, None)
                self._locks.pop(sid, None)
                self._topics.pop(sid, None)

    def _truncate(self, history: list[dict]) -> list[dict]:
        if len(history) <= MAX_HISTORY_MESSAGES + 1:
            return history
        system = history[0]
        recent = history[-(MAX_HISTORY_MESSAGES):]
        return [system] + recent

    async def respond_text(self, session_id: str, user_text: str) -> str:
        lock = self._ensure_session(session_id)
        async with lock:
            history = self._sessions[session_id]
            history.append({"role": "user", "content": user_text})
            self._save_message_to_db(session_id, "user", user_text)
            truncated = self._truncate(history)
            history[:] = truncated
            try:
                reply = await self._llm.chat(history)
            except Exception:
                history.pop()
                raise
            history.append({"role": "assistant", "content": reply})
            self._save_message_to_db(session_id, "assistant", reply)
            return reply

    async def wrap_up(self, session_id: str) -> str:
        lock = self._ensure_session(session_id)
        async with lock:
            history = self._sessions[session_id]
            history.append({"role": "system", "content": WRAP_UP_INSTRUCTION})
            truncated = self._truncate(history)
            history[:] = truncated
            reply = await self._llm.chat(history)
            history.append({"role": "assistant", "content": reply})
            self._save_message_to_db(session_id, "assistant", reply)
            return reply

    async def end_session(self, session_id: str, evaluator: Evaluator) -> EvaluationResult:
        lock = self._ensure_session(session_id)
        async with lock:
            history = self._sessions[session_id]

            with get_db_session() as db:
                session = db.exec(
                    select(DBSession).where(DBSession.id == session_id)
                ).first()
                if session is None:
                    raise SessionNotFoundError(f"Session not found: {session_id}")

                if session.ended_at is not None and session.radar_json:
                    return self._restore_evaluation_result(db, session_id, session.radar_json, session.comment)

                result = await evaluator.evaluate(history)

                session.radar_json = json.dumps(result.radar.model_dump())
                session.comment = result.comment
                session.ended_at = datetime.now(timezone.utc)
                if session.created_at:
                    session.duration_sec = int(
                        (session.ended_at - session.created_at).total_seconds()
                    )
                db.add(session)

                db.execute(delete(DBError).where(DBError.session_id == session_id))
                db.execute(delete(DBNewWord).where(DBNewWord.session_id == session_id))

                for e in result.errors:
                    db.add(DBError(
                        session_id=session_id,
                        type=e.type,
                        original=e.original,
                        correction=e.correction,
                        note=e.note,
                    ))
                for w in result.new_words:
                    db.add(DBNewWord(
                        session_id=session_id,
                        word=w.word,
                        translation=w.translation,
                    ))
                db.commit()

            return result

    def _restore_evaluation_result(
        self,
        db,
        session_id: str,
        radar_json: str,
        comment: str | None,
    ) -> EvaluationResult:
        try:
            radar = RadarScores(**json.loads(radar_json))
        except (json.JSONDecodeError, ValidationError):
            radar = RadarScores(vocabulary=50, grammar=50, fluency=50, comprehension=50)

        errors = db.exec(select(DBError).where(DBError.session_id == session_id)).all()
        new_words = db.exec(select(DBNewWord).where(DBNewWord.session_id == session_id)).all()

        return EvaluationResult(
            radar=radar,
            errors=[ErrorItem(type=e.type, original=e.original, correction=e.correction, note=e.note) for e in errors],
            new_words=[NewWordItem(word=w.word, translation=w.translation) for w in new_words],
            comment=comment or "",
        )

    def get_history(self, session_id: str) -> list[dict]:
        return list(self._sessions.get(session_id, []))

    def has_session(self, session_id: str) -> bool:
        return session_id in self._sessions

    def get_topic(self, session_id: str) -> Topic | None:
        return self._topics.get(session_id)


def topic_en_title(topic: Topic) -> str:
    return topic.title_en
