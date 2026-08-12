from __future__ import annotations

from app.llm.client import OllamaClient
from app.llm.prompts import emma_system_prompt


MAX_HISTORY_MESSAGES = 20


class DialogManager:
    def __init__(self, llm: OllamaClient, topic: str = "My family") -> None:
        self._llm = llm
        self._topic = topic
        self._sessions: dict[str, list[dict]] = {}

    def start_session(self, session_id: str, topic: str | None = None) -> None:
        effective_topic = topic or self._topic
        self._sessions[session_id] = [
            {"role": "system", "content": emma_system_prompt(effective_topic)}
        ]

    def _ensure_session(self, session_id: str) -> list[dict]:
        if session_id not in self._sessions:
            self.start_session(session_id)
        return self._sessions[session_id]

    def _truncate(self, history: list[dict]) -> list[dict]:
        if len(history) <= MAX_HISTORY_MESSAGES + 1:
            return history
        system = history[0]
        recent = history[-(MAX_HISTORY_MESSAGES):]
        return [system] + recent

    async def respond_text(self, session_id: str, user_text: str) -> str:
        history = self._ensure_session(session_id)
        history.append({"role": "user", "content": user_text})
        truncated = self._truncate(history)
        reply = await self._llm.chat(truncated)
        history.append({"role": "assistant", "content": reply})
        return reply

    def get_history(self, session_id: str) -> list[dict]:
        return list(self._sessions.get(session_id, []))

    def has_session(self, session_id: str) -> bool:
        return session_id in self._sessions