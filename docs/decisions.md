# AI English Tutor — зафиксированные решения

## Стек

| Компонент | Решение |
|-----------|---------|
| Бэкенд | Python 3.12, FastAPI, uvicorn |
| Фронтенд | React 19, TypeScript, Vite |
| STT | faster-whisper (`tiny`) |
| TTS | Silero TTS (`v3_en`, speaker `en_0`) |
| LLM | Ollama cloud API, модель `deepseek-v4-flash:0731-cloud` |
| База данных | SQLite + SQLModel + Alembic |
| Менеджер пакетов Python | uv |
| Тесты | pytest (backend), vitest + Testing Library (frontend) |

## STT

- **Модель:** `tiny` faster-whisper.
- **Устройство:** `auto` (MPS на Apple Silicon, CPU на остальных).
- **Compute type:** `int8`.
- **Формат входа:** webm/opus от MediaRecorder, конвертация в WAV через `pydub`.
- **Worker model:** subprocess worker (`backend/app/stt/worker.py`) для изоляции библиотек.

## TTS

- **Движок:** Silero TTS via `torch.hub`.
- **Язык/спикер:** `v3_en`, `en_0`.
- **Worker model:** subprocess worker (`backend/app/tts/worker.py`).
- **Формат выхода:** WAV bytes.

## LLM

- **Провайдер:** Ollama cloud-compatible API (OpenAI-compatible `/chat/completions`).
- **Модель:** `deepseek-v4-flash:0731-cloud`.
- **Температура диалога:** 0.7.
- **Температура evaluator:** 0.3.
- **Таймаут:** 60 сек (настраивается через `LLM_TIMEOUT`).
- **Оценка:** синхронный JSON-ответ, pydantic-валидация, 1 ретрай при невалидном JSON.

## Персонажи и режимы

| Персонаж | Режим | Особенности |
|----------|-------|-------------|
| Emma | free_talk | Дружелюбная беседа, A1-A2 |
| Tom | role_play | Играет роли (официант, врач и т.д.) |
| Grace | grammar | Фокус на целевой грамматике |
| Grace / Emma / Tom | description | Вопросы-уточнения who/what/where/when/why |

## База данных

- **SQLite** файл `backend/data/tutor.db`.
- **Миграции:** Alembic.
- **Таблицы:** `session`, `message`, `error`, `newword`.
- **Datetime:** UTC-aware через `UTCDateTime` TypeDecorator.

## Инфраструктура

- `make dev` — foreground backend + frontend.
- `make test` — backend unit tests.
- `docker compose up --build` — полный стек с Ollama.
- CI: GitHub Actions — backend tests, ruff, frontend tests, Docker build.
