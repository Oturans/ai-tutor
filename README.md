# AI English Tutor

[![CI](https://github.com/Oturans/ai-tutor/actions/workflows/ci.yml/badge.svg)](https://github.com/Oturans/ai-tutor/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A web application for developing conversational English skills (A1–A2).
A virtual teacher, free conversation on topics, text and voice modes
(push-to-talk), and a post-session skill assessment (radar).

## Features

- **Text and voice dialogue** with a virtual teacher (push-to-talk).
- **Topic catalog** across 4 modes: free talk, role-play, description, grammar.
- **3 teacher characters** (Emma, Tom, Grace) with distinct styles.
- **Post-session assessment**: skill radar, error list, new words, teacher
  comment.
- **Session history and statistics** (session count, total time, progress).
- **Local STT/TTS** (faster-whisper + Silero or macOS `say`) and **cloud LLM**
  (Ollama).

## Requirements

- Python 3.12+ (Intel Mac: `brew install python@3.12`)
- [uv](https://docs.astral.sh/uv/) — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Node.js 20+
- ffmpeg — `brew install ffmpeg`
- Ollama with a cloud model (default `deepseek-v4-flash:0731-cloud`)

## Installation

```bash
make install
```

## Running

In two terminals:

```bash
make dev-backend   # http://localhost:8000
make dev-frontend  # http://localhost:5173
```

Open http://localhost:5173

## Tests

```bash
make test
```

## Configuration

`backend/.env` (see `.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///data/tutor.db` | SQLite database |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Ollama API URL |
| `OLLAMA_API_KEY` | `ollama` | API key |
| `OLLAMA_MODEL` | `deepseek-v4-flash:0731-cloud` | LLM model |
| `WHISPER_MODEL` | `tiny` | Whisper model for STT |
| `TTS_ENGINE` | `silero` | TTS engine: `silero` or `say` (macOS) |
| `SAY_VOICE` | `Karen` | macOS `say` voice (when `TTS_ENGINE=say`) |
| `TTS_SPEAKER` | `en_0` | Silero TTS voice |
| `MAX_AUDIO_SIZE` | `10485760` | Max audio upload size in bytes |
| `PRELOAD_WORKERS` | `true` | Preload STT/TTS workers on startup |
| `PERF_LOG_ENABLED` | `false` | Write voice request timings to `/tmp/ai-tutor-perf.jsonl` |

## Database and migrations

Migrations are managed by [Alembic](https://alembic.sqlalchemy.org/en/latest/).

```bash
# Apply migrations
make db-upgrade

# Create a new automatic migration
make db-revision MESSAGE=add_user_table

# Current version
make db-current
```

## Architecture

- **Backend**: FastAPI, SQLite + SQLModel + Alembic, STT via faster-whisper
  (subprocess), TTS via Silero or macOS `say` (subprocess), LLM via Ollama.
- **Frontend**: React + Vite + TypeScript.
- STT and TTS run in separate subprocess workers to avoid library conflicts
  (ctranslate2 and torch).

See [docs/architecture.md](docs/architecture.md) for a detailed description.

## Docker

```bash
# Build and run everything (backend + frontend + ollama)
docker compose up --build
```

- Backend: http://localhost:8000
- Frontend: http://localhost:5173
- Ollama API: http://localhost:11434

## CI

The `.github/workflows/ci.yml` workflow runs backend tests, the Ruff linter,
and checks Docker image builds on every push/PR to `main`/`master`.

## Documentation

- [Architecture](docs/architecture.md)
- [Fixed decisions](docs/decisions.md)
- [Benchmark](docs/benchmark.md)
- [macOS `say` TTS experiment](docs/tts-say-experiment.md)
- [Planning docs](docs/planning/) (spec, stage plans, deferred TODO)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
