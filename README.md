# AI English Tutor

Веб-приложение для развития разговорных навыков английского (A1–A2).
Виртуальный учитель Emma, свободная беседа на тему "My family",
текстовый и голосовой режим (push-to-talk).

## Требования

- Python 3.12+ (Intel Mac: `brew install python@3.12`)
- [uv](https://docs.astral.sh/uv/) — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Node.js 20+
- ffmpeg — `brew install ffmpeg`
- Ollama с cloud-моделью (по умолчанию `glm-5.2:cloud`)

## Установка

```bash
make install
```

## Запуск

В двух терминалах:

```bash
make dev-backend   # http://localhost:8000
make dev-frontend  # http://localhost:5173
```

Открыть http://localhost:5173

## Тесты

```bash
make test
```

## Конфигурация

`backend/.env` (см. `.env.example`):

| Переменная | По умолчанию | Описание |
|------------|--------------|----------|
| `DATABASE_URL` | `sqlite:///data/tutor.db` | База данных SQLite |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | URL Ollama API |
| `OLLAMA_API_KEY` | `ollama` | API ключ |
| `OLLAMA_MODEL` | `deepseek-v4-flash:0731-cloud` | Модель LLM |
| `WHISPER_MODEL` | `tiny` | Модель Whisper для STT |
| `TTS_SPEAKER` | `en_0` | Голос Silero TTS |

## База данных и миграции

Миграции управляются [Alembic](https://alembic.sqlalchemy.org/en/latest/).

```bash
# Применить миграции
make db-upgrade

# Создать новую автоматическую миграцию
make db-revision MESSAGE=add_user_table

# Текущая версия
make db-current
```

## Архитектура

- **Бэкенд**: FastAPI, SQLite + SQLModel + Alembic, STT через faster-whisper
  (subprocess), TTS через Silero (subprocess), LLM через Ollama.
- **Фронтенд**: React + Vite + TypeScript.
- STT и TTS запускаются в отдельных subprocess-воркерах для избежания
  конфликта библиотек (ctranslate2 и torch).

## Docker

```bash
# Собрать и запустить всё (backend + frontend + ollama)
docker compose up --build
```

- Backend: http://localhost:8000
- Frontend: http://localhost:5173
- Ollama API: http://localhost:11434

## CI

Рабочий процесс `.github/workflows/ci.yml` запускает backend-тесты, линтер Ruff
и проверяет сборку Docker-образов при каждом push/PR в `main`/`master`.

## Структура

```
backend/
  app/
    main.py            # FastAPI app, lifespan, CORS
    config.py          # настройки из .env
    db/                # SQLModel models, database engine, Alembic entrypoint
    schemas.py         # Pydantic модели
    llm/               # Ollama клиент, промпты
    dialog/            # Dialog manager (история сессий)
    stt/               # Whisper transcriber + worker subprocess
    tts/               # Silero synth + worker subprocess
    routers/           # API эндпоинты
  alembic/             # миграции Alembic
  alembic.ini          # конфигурация Alembic
frontend/src/
  App.tsx              # главный компонент
  api/client.ts        # HTTP клиент
  hooks/useRecorder.ts # MediaRecorder push-to-talk
  components/          # Chat, MessageInput, PushToTalkButton, ModeToggle
```