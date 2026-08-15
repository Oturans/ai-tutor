# AI English Tutor — fixed decisions

## Stack

| Component | Decision |
|-----------|----------|
| Backend | Python 3.12, FastAPI, uvicorn |
| Frontend | React 19, TypeScript, Vite |
| STT | faster-whisper (`tiny`) |
| TTS | Silero TTS (`v3_en`, speaker `en_0`) |
| LLM | Ollama cloud API, model `deepseek-v4-flash:0731-cloud` |
| Database | SQLite + SQLModel + Alembic |
| Python package manager | uv |
| Tests | pytest (backend), vitest + Testing Library (frontend) |

## STT

- **Model:** `tiny` faster-whisper.
- **Device:** `auto` (MPS on Apple Silicon, CPU elsewhere).
- **Compute type:** `int8`.
- **Input format:** webm/opus from MediaRecorder, converted to WAV via `pydub`.
- **Worker model:** subprocess worker (`backend/app/stt/worker.py`) to isolate
  libraries.

## TTS

- **Engine:** Silero TTS via `torch.hub`.
- **Language/speaker:** `v3_en`, `en_0`.
- **Worker model:** subprocess worker (`backend/app/tts/worker.py`).
- **Output format:** WAV bytes.

## LLM

- **Provider:** Ollama cloud-compatible API (OpenAI-compatible
  `/chat/completions`).
- **Model:** `deepseek-v4-flash:0731-cloud`.
- **Dialogue temperature:** 0.7.
- **Evaluator temperature:** 0.3.
- **Timeout:** 60 sec (configurable via `LLM_TIMEOUT`).
- **Assessment:** synchronous JSON response, pydantic validation, 1 retry on
  invalid JSON.

## Characters and modes

| Character | Mode | Features |
|-----------|------|----------|
| Emma | free_talk | Friendly conversation, A1-A2 |
| Tom | role_play | Plays roles (waiter, doctor, etc.) |
| Grace | grammar | Focus on target grammar |
| Grace / Emma / Tom | description | Clarifying questions who/what/where/when/why |

## Database

- **SQLite** file `backend/data/tutor.db`.
- **Migrations:** Alembic.
- **Tables:** `session`, `message`, `error`, `newword`.
- **Datetime:** UTC-aware via the `UTCDateTime` TypeDecorator.

## Infrastructure

- `make dev` — foreground backend + frontend.
- `make test` — backend unit tests.
- `docker compose up --build` — full stack with Ollama.
- CI: GitHub Actions — backend tests, ruff, frontend tests, Docker build.
