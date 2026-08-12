# Этап 1 — Детальный план реализации
# Скелет проекта + рабочий диалог (текст + голос)

## Зафиксированные решения

| Параметр | Решение |
|----------|---------|
| Бэкенд | Python 3.11+, FastAPI, uvicorn |
| Менеджер пакетов Python | uv |
| Фронтенд | React + Vite + TypeScript, vanilla React (без роутера/стора) |
| STT (локально) | faster-whisper, модель tiny (CTranslate2, Metal на macOS) |
| TTS (локально) | Silero TTS (en, через pip) |
| LLM (облако) | ollama cloud — URL/токен/модель через .env |
| Сессии | session_id = uuid, хранится в localStorage на фронте, история — in-memory на бэкенде |
| Запись речи | Push-to-talk (MediaRecorder) |
| Тема/персонаж | Emma, free talk, "My family" (захардкожено в коде) |
| Запуск | Makefile |
| Голос в этапе 1 | Да, полный (объединяем этапы 1+2) |

---

## Структура проекта (итоговая)

```
ai-tutor/
  backend/
    pyproject.toml
    .env.example
    app/
      __init__.py
      main.py                # FastAPI app, CORS, роутеры, lifespan (загрузка моделей)
      config.py              # настройки из .env
      schemas.py             # Pydantic-модели
      llm/
        __init__.py
        client.py            # асинхронный клиент ollama cloud
        prompts.py           # системный промпт Emma
      dialog/
        __init__.py
        manager.py           # DialogManager — история сессий, сборка контекста
      stt/
        __init__.py
        transcriber.py       # WhisperTranscriber — faster-whisper
      tts/
        __init__.py
        synth.py             # TTSSynthesizer — Silero
      routers/
        __init__.py
        dialog.py            # POST /api/dialog/message (текст)
                            # POST /api/dialog/voice (голос)
        health.py            # GET /api/health
    tests/
      __init__.py
      test_dialog_manager.py
      test_health.py
  frontend/
    package.json
    vite.config.ts
    tsconfig.json
    index.html
    src/
      main.tsx
      App.tsx
      api/
        client.ts            # fetch-обёртки
      hooks/
        useRecorder.ts       # MediaRecorder push-to-talk
      components/
        Chat.tsx             # список сообщений
        MessageInput.tsx     # текстовый ввод
        PushToTalkButton.tsx # кнопка записи
        ModeToggle.tsx       # переключатель текст/голос
      types.ts               # типы (Message, Session)
  docs/
    spec.md
    plan.md
    plan-stage-1.md          # этот файл
    decisions.md             # появится после замеров/проверок
  Makefile
  .gitignore
```

---

## Шаг 1 — Инициализация проекта и базовая структура

### 1.1 Корневые файлы
- Создать `.gitignore`: `__pycache__/`, `.venv/`, `node_modules/`,
  `dist/`, `.env`, `*.pyc`, `backend/.env`, модели Silero/Whisper
  в кэше (прописать пути).
- Создать `Makefile` (см. шаг 8).
- `git init`, первый коммит.

### 1.2 Бэкенд — инициализация
- `uv init backend` (создаст pyproject.toml).
- Зависимости (через `uv add`):
  - runtime: `fastapi`, `uvicorn[standard]`, `httpx`, `pydantic`,
    `python-dotenv`, `faster-whisper`, `silero` (или `silero-tts` —
    уточнить имя пакета), `numpy`, `soundfile`, `pydub`, `av`.
  - dev: `pytest`, `pytest-asyncio`, `httpx` (для тестов).
- Создать структуру директорий `backend/app/...` по схеме выше.
- `backend/.env.example`:
  ```
  OLLAMA_BASE_URL=http://localhost:11434/v1
  OLLAMA_API_KEY=ollama
  OLLAMA_MODEL=gemma3:4b
  WHISPER_MODEL=tiny
  WHISPER_DEVICE=auto          # auto/cpu/gpu — на macOS auto→Metal
  WHISPER_COMPUTE_TYPE=int8    # для tiny подойдёт
  TTS_LANGUAGE=en
  CORS_ORIGINS=http://localhost:5173
  ```
- `backend/.env` — копия .env.example с реальными значениями (в
  .gitignore).

### 1.3 Фронтенд — инициализация
- `npm create vite@latest frontend -- --template react-ts`.
- Зависимости: пока только дефолтные от Vite. Позже `recharts` (на
  этапе 4).
- В `vite.config.ts` — прокси `/api` → `http://localhost:8000`
  (чтобы фронт ходил на бэкенд без CORS-костылей; но CORS тоже
  включаем на бэкенде для надёжности).
- Создать структуру `frontend/src/...` по схеме.

### 1.4 Проверка шага 1
- `make dev-backend` поднимает FastAPI на :8000, `GET /api/health`
  → `{"status":"ok"}`.
- `make dev-frontend` поднимает Vite на :5173, вижу дефолтную
  страницу React.

---

## Шаг 2 — Конфигурация бэкенда

### 2.1 config.py
- Класс `Settings` (pydantic-settings или ручная загрузка .env через
  python-dotenv).
- Поля: `ollama_base_url`, `ollama_api_key`, `ollama_model`,
  `whisper_model`, `whisper_device`, `whisper_compute_type`,
  `tts_language`, `cors_origins` (список из строки через запятую).
- Singleton-экземпляр `settings`.

### 2.2 schemas.py
- `DialogTextRequest`: `session_id: str`, `text: str`.
- `DialogTextResponse`: `session_id: str`, `reply: str`,
  `user_transcript: str | None`.
- `DialogVoiceResponse`: `session_id: str`, `user_transcript: str`,
  `reply_text: str`, `audio_url: str`.
- `HealthResponse`: `status: str`.
- `MessageRole`: enum `user` / `assistant`.

### 2.3 Проверка шага 2
- Импорт `app.config.settings` работает, переменные читаются из .env.

---

## Шаг 3 — LLM-клиент (ollama cloud)

### 3.1 llm/client.py
- Класс `OllamaClient`:
  - `__init__`: принимает base_url, api_key, model; создаёт
    `httpx.AsyncClient` с таймаутом 60 сек.
  - `async def chat(messages: list[dict], temperature: float = 0.7)
    -> str`:
    - POST `{base_url}/chat/completions` (OpenAI-совместимый
      эндпоинт ollama).
    - Тело: `{"model": ..., "messages": ..., "temperature": ...,
      "stream": false}`.
    - Заголовок: `Authorization: Bearer {api_key}`.
    - Парсинг: `response.json()["choices"][0]["message"]["content"]`.
  - `async def close()` — закрытие httpx-клиента.
- Обработка ошибок: `httpx.TimeoutException`, `httpx.HTTPError` →
  кастомное `LLMError("LLM unavailable: ...")`.

### 3.2 llm/prompts.py
- `def emma_system_prompt(topic: str = "My family") -> str`:
  ```
  You are Emma, a friendly English teacher for beginners (A1-A2).
  You are having a free-talk conversation about: {topic}.

  Rules:
  - Speak only English.
  - Keep your replies short: 1-3 sentences.
  - Use simple vocabulary and grammar (A1-A2 level).
  - If the learner makes a critical error that breaks meaning,
    naturally echo the correct version in your reply. Do NOT
    explicitly correct or explain.
  - Be warm, encouraging, and ask follow-up questions to keep
    the conversation going.
  - Do NOT use Russian. Do NOT explain grammar rules.

  Start the conversation with a friendly greeting about the topic.
  ```
- `STARTER_REPLIES` — dict с готовой первой репликой на случай,
  если нужно сразу показать старт (напр. "Hi! Do you have a big
  family? Tell me about them!"). Пока можно не использовать,
  начать диалог с приветствия пользователя и дать Emma ответить
  первой на пустой ввод, либо пользователь пишет первым.

### 3.3 Проверка шага 3
- Тест: `async def test_ollama_chat()` — отправить простой промпт,
  проверить что приходит строка-ответ. Запускать вручную (нужен
  ollama cloud доступ).

---

## Шаг 4 — Dialog Manager

### 4.1 dialog/manager.py
- `class DialogManager`:
  - `_sessions: dict[str, list[dict]]` — in-memory хранилище
    (session_id → список сообщений в формате OpenAI
    `[{role, content}]`).
  - `def start_session(session_id: str, topic: str = "My
    family")`:
    - Инициализирует историю: `[{role: "system", content:
      emma_system_prompt(topic)}]`.
    - Опционально добавляет стартовую реплику ассистента
      (возвращается отдельно, НЕ добавляется в LLM-историю как
      user-сообщение).
  - `async def respond_text(session_id: str, user_text: str)
    -> str`:
    - Проверяет что сессия существует (если нет — стартует с
      дефолтной темой "My family").
    - Добавляет `{role: "user", content: user_text}` в историю.
    - Вызывает `ollama_client.chat(history)`.
    - Добавляет `{role: "assistant", content: reply}` в историю.
    - Возвращает reply.
  - `def get_history(session_id: str) -> list[dict]` — для
    отладки/тестов.
  - Ограничение истории: последние 20 сообщений + системный промпт
    (чтобы не переполнять контекст gemma3:4b).

### 4.2 Создание сессии
- Сессия создаётся лениво: при первом запросе с неизвестным
  `session_id` — `start_session()` автоматически.
- Отдельный эндпоинт `POST /api/dialog/start` НЕ нужен на этапе 1
  (тема захардкожена). Фронт генерирует uuid и шлёт сразу.

### 4.3 Тесты (tests/test_dialog_manager.py)
- Мок `OllamaClient` (через dependency injection или monkeypatch):
  - `test_start_session_creates_history_with_system_prompt` —
    после start_session в истории есть system-сообщение.
  - `test_respond_text_adds_user_and_assistant_messages` —
    после respond_text в истории 2 новых сообщения.
  - `test_unknown_session_auto_starts` — запрос с неизвестным id
    не падает, создаёт сессию.
  - `test_history_truncation` — после 25 сообщений в промпте
    остаётся системный + последние 20.

### 4.4 Проверка шага 4
- `pytest backend/tests/test_dialog_manager.py` — зелёный.

---

## Шаг 5 — STT (faster-whisper)

### 5.1 stt/transcriber.py
- `class WhisperTranscriber`:
  - `__init__(model_name, device, compute_type)`:
    - `from faster_whisper import WhisperModel`
    - `self._model = WhisperModel(model_name, device=device,
      compute_type=compute_type)`
    - Загрузка модели происходит здесь (первый запуск скачает
      модель ~75MB для tiny).
  - `async def transcribe(audio_bytes: bytes, sample_rate: int =
    16000) -> str`:
    - Конвертация входного аудио (webm/opus из браузера) →
      16kHz моно wav:
      - Вариант A: `pydub.AudioSegment.from_file(io.BytesIO(audio_bytes))`
        → `set_frame_rate(16000).set_channels(1)`.
      - Вариант B: `av` (быстрее, без ffmpeg зависимости в Python).
      - Начать с pydub (проще), если медленно — перейти на av.
      - Требует установленный ffmpeg в системе (на macOS `brew
        install ffmpeg`).
    - `segments, _ = self._model.transcribe(wav_array, language="en")`
    - Склеить тексты сегментов, вернуть строку.
  - Запуск в `async` обёртке: faster-whisper синхронный, поэтому
    оборачиваем в `asyncio.to_thread()` чтобы не блокировать
    event loop.

### 5.2 Жизненный цикл модели
- В `main.py` через `lifespan` (FastAPI):
  ```python
  @asynccontextmanager
  async def lifespan(app):
      # загрузка моделей при старте
      app.state.whisper = WhisperTranscriber(...)
      app.state.tts = TTSSynthesizer(...)
      app.state.llm = OllamaClient(...)
      app.state.dialog = DialogManager(app.state.llm)
      yield
      # очистка
      await app.state.llm.close()
  ```
- Модели грузятся ОДИН раз при старте сервера, переиспользуются
  между запросами.

### 5.3 Проверка шага 5
- Вручную: записать webm-аудио (можно через браузер), отправить
  на `POST /api/stt` (временный эндпоинт для теста) → получить
  текст. Или проверить в составе шага 7.

---

## Шаг 6 — TTS (Silero)

### 6.1 tts/synth.py
- `class TTSSynthesizer`:
  - `__init__(language: str = "en")`:
    - `import torch`
    - `self._model, _ = torch.hub.load(
        'snakers4/silero-models:master',
        'silero_tts',
        language=language,
        speaker='en_0'  # или en_1, en_2 — выбрать по качеству
      )`
    - Модель скачается при первом вызове (~30MB).
    - `self._model.to(torch.device('cpu'))` — на CPU достаточно
      для A1-A2 коротких реплик; если есть Metal — можно
      `torch.device('mps')`, но Silero на MPS может быть
      нестабилен, начать с CPU.
  - `async def synthesize(text: str) -> bytes`:
    - `audio = self._model.apply_tts(text=text, speaker="en_0",
      sample_rate=24000)`
    - Конвертация tensor → numpy → WAV байты через `soundfile`:
      `sf.write(buf, audio.numpy(), 24000, format='WAV')`.
    - Вернуть bytes.
  - Оборачиваем в `asyncio.to_thread()` (torch синхронный).
  - Ограничение: если текст длиннее ~500 символов — разбить на
    предложения и склеить аудио. На этапе 1 реплики короткие,
    можно не делать.

### 6.2 Хранение сгенерированного аудио
- Вариант: возвращать audio как base64 в JSON-ответе
  (`audio_base64` поле). Проще, без файлового хранилища.
  Минус — большой ответ (~50KB на короткую реплику).
- Вариант: сохранять в `backend/audio_cache/{uuid}.wav`, отдавать
  `audio_url = /api/audio/{uuid}`. Чище для фронта, но нужно
  хранилище.
- **Выбираем**: base64 в JSON на этапе 1 (проще), на этапе 5
  перейдём на файлы если понадобится.

### 6.3 Проверка шага 6
- Вручную: `POST /api/tts` с телом `{"text": "Hello, how are
  you?"}` → WAV-аудио, воспроизводится.

---

## Шаг 7 — API эндпоинты

### 7.1 routers/health.py
- `GET /api/health` → `{"status": "ok"}`.
- Тест: `test_health.py` — `httpx.AsyncClient` + FastAPI
  `TestClient`, проверка 200.

### 7.2 routers/dialog.py — текстовый режим
- `POST /api/dialog/message`:
  - Request: `DialogTextRequest` (session_id, text).
  - Логика:
    1. `reply = await dialog_manager.respond_text(session_id, text)`.
    2. Return `DialogTextResponse(session_id, reply, None)`.
  - Обработка ошибок: `LLMError` → HTTP 503 с сообщением.

### 7.3 routers/dialog.py — голосовой режим
- `POST /api/dialog/voice`:
  - Request: multipart form-data: `audio` (file), `session_id`
    (form field).
  - Логика:
    1. `user_text = await whisper.transcribe(audio_bytes)` —
       распознанный текст пользователя.
    2. Если `user_text` пустой/мусор → вернуть
       `{"session_id", "user_transcript": "", "reply_text": "",
       "audio_base64": "", "error": "Could not recognize speech"}`
       с HTTP 200 (не ошибка для клиента, просто попросить
       повторить).
    3. `reply_text = await dialog_manager.respond_text(session_id,
       user_text)`.
    4. `audio_bytes = await tts.synthesize(reply_text)`.
    5. `audio_base64 = base64.b64encode(audio_bytes).decode()`.
    6. Return `DialogVoiceResponse`:
       `{"session_id", "user_transcript": user_text, "reply_text":
       reply_text, "audio_base64": "..."}`.
  - Обработка ошибок: STT-ошибка → 500, LLM-ошибка → 503,
    TTS-ошибка → 200 с reply_text но без audio (фоллбэк — текст
    есть, озвучки нет).

### 7.4 main.py — сборка
- Импорт роутеров, `app.include_router(...)`.
- CORS middleware: `allow_origins=settings.cors_origins`.
- `lifespan` — загрузка моделей (шаг 5.2, 6.1).
- Запуск: `uvicorn app.main:app --reload --port 8000`.

### 7.5 Проверка шага 7
- `curl -X POST http://localhost:8000/api/dialog/message \
  -H "Content-Type: application/json" \
  -d '{"session_id":"test1","text":"I have a sister"}'`
  → ответ Emma в стиле A1-A2.
- `curl -X POST http://localhost:8000/api/dialog/voice \
  -F "audio=@test.webm" -F "session_id=test1"` → JSON с
  transcript + reply + audio_base64.

---

## Шаг 8 — Makefile

```makefile
.PHONY: dev dev-backend dev-frontend install install-backend install-frontend clean

install: install-backend install-frontend

install-backend:
	cd backend && uv sync

install-frontend:
	cd frontend && npm install

dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev-frontend:
	cd frontend && npm run dev

dev:
	@echo "Run in two terminals:"
	@echo "  make dev-backend"
	@echo "  make dev-frontend"
```

> На macOS для параллельного запуска можно использовать `make dev`
> с фоном, но два терминала надёжнее. На этапе 5 заменим на
> `concurrently` или `honcho`.

---

## Шаг 9 — Фронтенд: экран сессии

### 9.1 types.ts
```typescript
interface Message {
  id: string;
  role: "user" | "assistant";
  text: string;
  audioBase64?: string;   // для голосовых ответов
}
```

### 9.2 api/client.ts
- `async function sendText(sessionId: string, text: string):
  Promise<{reply: string}>` — POST `/api/dialog/message`.
- `async function sendVoice(sessionId: string, audioBlob: Blob):
  Promise<{userTranscript: string, replyText: string,
  audioBase64: string}>` — POST `/api/dialog/voice` (FormData).
- Базовый URL: `/api` (через vite proxy) или
  `http://localhost:8000/api` напрямую.

### 9.3 hooks/useRecorder.ts
- `function useRecorder()` → `{ isRecording, start, stop, error }`:
  - `start()`:
    - `navigator.mediaDevices.getUserMedia({ audio: true })`.
    - `new MediaRecorder(stream)` → `mimeType: "audio/webm;
      codecs=opus"`.
    - Собираем chunks в `ondataavailable`.
    - Флаг `isRecording = true`.
  - `stop(): Promise<Blob>`:
    - Останавливаем recorder, stream (треки).
    - Склеиваем chunks → Blob.
    - Флаг `isRecording = false`.
    - Возвращаем Blob.
  - `error` — если getUserMedia недоступен / отказал.
  - Очистка: `useEffect` cleanup останавливает stream при
    unmount.

### 9.4 components/PushToTalkButton.tsx
- Props: `onRecordComplete: (blob: Blob) => void`, `disabled:
  boolean`, `isProcessing: boolean`.
- Поведение:
  - `onMouseDown` / `onTouchStart` → `recorder.start()`.
  - `onMouseUp` / `onMouseLeave` / `onTouchEnd` →
    `recorder.stop()` → `onRecordComplete(blob)`.
  - Состояния кнопки:
    - idle → "Hold to speak" (микрофон иконка).
    - recording → "Recording…" (пульсирующий красный).
    - processing → "Processing…" (спиннер, disabled).
- Визуал: минимальный CSS, круглая кнопка.

### 9.5 components/Chat.tsx
- Props: `messages: Message[]`.
- Рендер: список сообщений, user — справа, assistant — слева.
- Если у сообщения есть `audioBase64` → кнопка-иконка "play"
  (создаёт `<audio>` из base64 data URL и играет).
- Автоскролл вниз при новых сообщениях (`useRef` + `useEffect`).

### 9.6 components/MessageInput.tsx
- Props: `onSend: (text: string) => void`, `disabled: boolean`.
- Textarea + кнопка "Send". Enter — отправка, Shift+Enter —
  перенос строки.
- Очистка после отправки.

### 9.7 components/ModeToggle.tsx
- Props: `mode: "text" | "voice"`, `onChange`.
- Две кнопки-таба: "Text" / "Voice".
- Определяет что показывать внизу: MessageInput или
  PushToTalkButton.

### 9.8 App.tsx — связка
- Состояние:
  - `messages: Message[]`.
  - `mode: "text" | "voice"` (из localStorage, дефолт "voice").
  - `sessionId: string` — из localStorage, если нет —
    `crypto.randomUUID()` → сохранить.
  - `isProcessing: boolean`.
- При монтировании: ничего не отправляем, ждём первую реплику
  пользователя. (Альтернатива: автоматически запросить
  приветствие Emma — добавить потом.)
- `handleSendText(text)`:
  1. Добавить user-сообщение в `messages`.
  2. `isProcessing = true`.
  3. `const { reply } = await sendText(sessionId, text)`.
  4. Добавить assistant-сообщение.
  5. `isProcessing = false`.
- `handleSendVoice(blob)`:
  1. `isProcessing = true`.
  2. `const { userTranscript, replyText, audioBase64 } =
     await sendVoice(sessionId, blob)`.
  3. Добавить user-сообщение с `userTranscript`.
  4. Добавить assistant-сообщение с `replyText` + `audioBase64`.
  5. Авто-воспроизведение ответа: создать `<audio>` из base64,
     `audio.play()`.
  6. `isProcessing = false`.
- Обработка ошибок: try/catch, показывать в чате как
  assistant-сообщение с текстом ошибки ("Something went wrong,
  please try again").
- Лэйаут:
  - Заголовок: "AI English Tutor — Emma / My family".
  - Чат (заполняет основную площадь).
  - Внизу: ModeToggle + (MessageInput | PushToTalkButton).

### 9.9 vite.config.ts — прокси
```typescript
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
});
```

### 9.10 Проверка шага 9
- Открываю `http://localhost:5173`.
- Текстовый режим: пишу "I have a sister" → вижу ответ Emma.
- Голосовой режим: удерживаю кнопку → говорю → отпускаю →
  вижу свой распознанный текст + ответ Emma текстом + слышу
  озвучку.
- История диалога сохраняется в рамках сессии, Emma помнит
  контекст (проверить: "I have a sister" → "She is 20" → Emma
  должен связать с предыдущим).

---

## Шаг 10 — Тесты и smoke-проверка

### 10.1 Unit-тесты (backend/tests/)
- `test_health.py` — `GET /api/health` возвращает 200 + ok.
- `test_dialog_manager.py` (из шага 4.3) — логика менеджера с
  мок-LLM.
- Запуск: `cd backend && uv run pytest`.

### 10.2 Smoke-проверка (вручную)
- Полный пользовательский путь:
  1. `make install` → установка зависимостей.
  2. `make dev-backend` в одном терминале.
  3. `make dev-frontend` в другом.
  4. Открыть localhost:5173.
  5. Текст: "Hello, my name is Ivan" → ответ Emma.
  6. "I have a big family" → ответ Emma с echo-коррекцией если
     ошибка.
  7. "My sister live in Moscow" → Emma echo: "Your sister lives
     in Moscow! What does she do?"
  8. Переключить на голос → сказать "She is student" → получить
     распознанный текст + ответ + озвучку.
  9. Переключить обратно на текст — история сохраняется.
  10. Обновить страницу — новая сессия (новый uuid), история
      пустая (expected для этапа 1, БД на этапе 4).

### 10.3 Критерии готовности этапа 1
- [ ] `make install` устанавливает всё без ошибок.
- [ ] `make dev-backend` + `make dev-frontend` поднимают проект.
- [ ] Текстовый диалог работает: Emma отвечает в стиле A1-A2,
      помнит контекст, echo-корректирует критичные ошибки.
- [ ] Голосовой диалог работает: push-to-talk → распознавание →
      ответ → озвучка.
- [ ] Переключение текст/голос работает, история общая.
- [ ] Unit-тесты dialog manager + health зелёные.
- [ ] Smoke-путь (10.2) проходит полностью.

---

## Системные зависимости (внешние)

Перед запуском установить:
- **Python 3.11+** — для бэкенда.
- **uv** — `curl -LsSf https://astral.sh/uv/install.sh | sh`.
- **Node.js 20+** — для фронтенда.
- **ffmpeg** — для конвертации аудио (pydub): `brew install
  ffmpeg` на macOS.
- **ollama cloud доступ** — URL/токен/модель в `backend/.env`.
  (Локальная gemma3:4b тоже работает как фоллбэк для разработки.)

Модели скачиваются автоматически при первом запуске:
- Whisper tiny (~75 MB) — faster-whisper скачает в кэш.
- Silero TTS en (~30 MB) — torch.hub скачает в кэш.

---

## Риски и митигация

| Риск | Митигация |
|------|-----------|
| gemma3:4b (или cloud-модель) плохо держит A1-A2 уровень / русские вставки | Попробовать другой промпт; если не помогает — попробовать модель побольше на cloud |
| faster-whisper на macOS медленно без Metal | Замерить; если >2 сек на 5 сек аудио — попробовать whisper.cpp или device=cpu с int8 |
| Silero en-голос звучит роботизированно | Попробовать других speakers (en_0..en_4); если плохо — перейти на Piper |
| Конвертация webm→wav через pydub медленная | Перейти на `av` (PyAV) — быстрее, без ffmpeg в системе |
| Audio base64 в JSON слишком тяжёлый | Перейти на файловое хранилище + `GET /api/audio/{id}` |
| Браузер не даёт доступ к микрофону (HTTPS requirement) | localhost — работает без HTTPS; для удалённого доступа позже |

---

## Что НЕ делаем на этапе 1 (явно)

- Каталог тем и выбор темы — захардкожено Emma + My family.
- Выбор персонажа — только Emma.
- База данных / сохранение сессий — только in-memory.
- Оценка (радар, ошибки, новые слова) — этап 4.
- Экраны: главная, история, результаты — только экран сессии.
- VAD (авто-определение речи) — только push-to-talk.
- Роутинг на фронте (React Router) — одна страница.
| Stop word handling | — |

## Оценка трудозатрат

| Шаг | Объём |
|-----|-------|
| 1. Инициализация | 0.5 дня |
| 2. Конфигурация | 0.5 дня |
| 3. LLM-клиент | 0.5 дня |
| 4. Dialog Manager + тесты | 0.5 дня |
| 5. STT (Whisper) | 0.5–1 день |
| 6. TTS (Silero) | 0.5 дня |
| 7. API эндпоинты | 0.5 дня |
| 8. Makefile | 0.25 дня |
| 9. Фронтенд | 1–1.5 дня |
| 10. Тесты + smoke | 0.5 дня |
| **Итого** | **~5–6 дней** |