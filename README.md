# AI English Tutor

Веб-приложение для развития разговорных навыков английского (A1–A2).
Виртуальный учитель Emma, свободная беседа на тему "My family",
текстовый и голосовой режим (push-to-talk).

## Требования

- Python 3.12+ (Intel Mac: `brew install python@3.12`)
- [uv](https://docs.astral.sh/uv/) — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Node.js 20+
- ffmpeg — `brew install ffmpeg`
- Ollama с моделью (по умолчанию `gemma3:4b`) — `ollama pull gemma3:4b`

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
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | URL Ollama API |
| `OLLAMA_API_KEY` | `ollama` | API ключ |
| `OLLAMA_MODEL` | `gemma3:4b` | Модель LLM |
| `WHISPER_MODEL` | `tiny` | Модель Whisper для STT |
| `TTS_SPEAKER` | `en_0` | Голос Silero TTS |

## Архитектура

- **Бэкенд**: FastAPI, STT через faster-whisper (subprocess), TTS через
  Silero (subprocess), LLM через Ollama.
- **Фронтенд**: React + Vite + TypeScript.
- STT и TTS запускаются в отдельных subprocess-воркерах для избежания
  конфликта библиотек (ctranslate2 и torch).

## Структура

```
backend/app/
  main.py            # FastAPI app, lifespan, CORS
  config.py          # настройки из .env
  schemas.py         # Pydantic модели
  llm/               # Ollama клиент, промпты
  dialog/            # Dialog manager (история сессий)
  stt/               # Whisper transcriber + worker subprocess
  tts/               # Silero synth + worker subprocess
  routers/           # API эндпоинты
frontend/src/
  App.tsx            # главный компонент
  api/client.ts      # HTTP клиент
  hooks/useRecorder.ts  # MediaRecorder push-to-talk
  components/        # Chat, MessageInput, PushToTalkButton, ModeToggle
```