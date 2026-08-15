# Architecture

This document describes the high-level architecture of AI English Tutor.

## Overview

AI English Tutor is a web application for practicing conversational English
(A1–A2). A user talks to a virtual teacher by voice or text in short sessions,
then receives a skill assessment.

The system is split into:

- **Frontend** — React + Vite + TypeScript SPA.
- **Backend** — FastAPI (Python 3.12) with SQLite storage.
- **Local AI services** — STT (faster-whisper) and TTS (Silero or macOS `say`),
  running as subprocess workers.
- **Cloud LLM** — Ollama (OpenAI-compatible API) for dialogue and assessment.

## Voice request flow

```
Browser (MediaRecorder)
  │  webm/opus audio
  ▼
Backend /api/dialog/voice
  ├── STT worker (faster-whisper)  → user transcript
  ├── Dialog manager                → LLM (Ollama) → teacher reply
  ├── TTS worker (Silero / say)     → audio bytes
  └── Response: transcript + reply + audio (base64)
```

1. The browser records audio with `MediaRecorder` and uploads it as a
   multipart form.
2. The backend converts the audio to WAV and sends it to the STT worker, which
   returns the recognized text.
3. The dialog manager builds the LLM context (system prompt + history + user
   text) and calls Ollama to get the teacher's reply.
4. The TTS worker synthesizes the reply into audio.
5. The response returns the transcript, the reply text, and the audio as
   base64.

## Subprocess workers

STT and TTS run in separate subprocess workers to isolate conflicting native
libraries (ctranslate2 for faster-whisper and torch for Silero).

- Workers are started lazily (or preloaded via `PRELOAD_WORKERS`) and kept
  alive between requests.
- Communication uses a line-delimited JSON protocol over stdin/stdout.
- Worker stderr is forwarded to `/tmp/ai-tutor-stt-worker.log` for debugging.

## Backend structure

```
backend/app/
  main.py            # FastAPI app, lifespan, CORS, router wiring
  config.py          # settings from .env
  schemas.py         # Pydantic request/response models
  catalog/topics.py  # topic catalog (dataclasses)
  llm/               # Ollama client + system prompts
  dialog/manager.py  # session history, context assembly, LLM calls
  stt/               # Whisper transcriber + worker subprocess
  tts/               # Silero synth + say synth + worker subprocess
  evaluator/         # post-session assessment (radar, errors, words)
  db/                # SQLModel models, engine, Alembic entrypoint
  routers/           # API endpoints
```

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/catalog` | Topic catalog (optional `?mode=`) |
| POST | `/api/dialog/start` | Start a session, returns starter reply |
| POST | `/api/dialog/message` | Send a text message |
| POST | `/api/dialog/voice` | Send voice audio (multipart) |
| POST | `/api/dialog/wrap-up` | Request a wrap-up reply |
| POST | `/api/dialog/end` | End a session and get the assessment |
| GET | `/api/sessions` | List of sessions |
| GET | `/api/sessions/{id}` | Session detail with messages and assessment |
| GET | `/api/stats/summary` | Aggregate statistics |

## Data model

SQLite database (`backend/data/tutor.db`), managed with Alembic migrations:

- `session` — id, topic, mode, character, timestamps, radar JSON, comment.
- `message` — role (system/user/assistant), content, timestamp.
- `error` — type, original, correction, note.
- `newword` — word, translation.

## Configuration

All configuration is read from `backend/.env` (see `.env.example`). Key
variables: `OLLAMA_*`, `WHISPER_*`, `TTS_ENGINE`, `SAY_VOICE`, `MAX_AUDIO_SIZE`,
`PRELOAD_WORKERS`, `PERF_LOG_ENABLED`. See the [README](../README.md) for the
full table.

## Performance

Voice requests are traced to `/tmp/ai-tutor-perf.jsonl` when
`PERF_LOG_ENABLED=true`. See [benchmark.md](benchmark.md) for measured
latencies.
