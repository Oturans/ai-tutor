from __future__ import annotations

import asyncio
import time

from app.llm.client import OllamaClient
from app.llm.prompts import emma_system_prompt


MAX_HISTORY_MESSAGES = 20
MAX_SESSIONS = 100
SESSION_TTL_SEC = 3600  # 1 hour


class DialogManager:
    def __init__(self, llm: OllamaClient, topic: str = "My family") -> None:
        self._llm = llm
        self._topic = topic
        self._sessions: dict[str, list[dict]] = {}
        self._last_used: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def start_session(self, session_id: str, topic: str | None = None) -> None:
        effective_topic = topic or self._topic
        self._sessions[session_id] = [
            {"role": "system", "content": emma_system_prompt(effective_topic)}
        ]
        self._last_used[session_id] = time.monotonic()
        self._locks[session_id] = asyncio.Lock()

    def _ensure_session(self, session_id: str) -> asyncio.Lock:
        if session_id not in self._sessions:
            self.start_session(session_id)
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
        if len(self._sessions) > MAX_SESSIONS:
            sorted_sids = sorted(self._last_used, key=lambda s: self._last_used[s])
            for sid in sorted_sids[: len(self._sessions) - MAX_SESSIONS]:
                self._sessions.pop(sid, None)
                self._last_used.pop(sid, None)
                self._locks.pop(sid, None)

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
            truncated = self._truncate(history)
            try:
                reply = await self._llm.chat(truncated)
            except Exception:
                history.pop()
                raise
            history.append({"role": "assistant", "content": reply})
            return reply

    def get_history(self, session_id: str) -> list[dict]:
        return list(self._sessions.get(session_id, []))

    def has_session(self, session_id: str) -> bool:
        return session_id in self._sessions