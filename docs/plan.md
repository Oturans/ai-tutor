# AI English Tutor — план реализации

## Решения зафиксированные

| Параметр | Решение |
|----------|---------|
| Фронтенд | React + Vite + TypeScript |
| Бэкенд | Python 3.11+ / FastAPI / uvicorn |
| STT | faster-whisper (локально) |
| TTS | Silero или Piper (локально) — выбрать на этапе 0 |
| LLM | ollama cloud — конкретную модель(и) выбрать на этапе 0 |
| Хранилище | SQLite (sqlmodel) |
| Запись речи | Push-to-talk |
| Тесты | Unit на dialog manager + evaluator, smoke на ключевые потоки |
| Очередность | Сначала рабочий диалог (голос+текст, один режим), затем расширяем |

---

## Этап 0 — Замеры и выбор компонентов

**Цель:** снять неопределённость по моделям и латентности до начала
разработки. Результат — зафиксированные решения в `docs/decisions.md`.

### 0.1 Замер STT (faster-whisper)
- Установить `faster-whisper`, протестировать модели `tiny` и `base`
  на 3–5 коротких аудио (английский, A1 уровень, 5–15 сек).
- Замерить: время распознавания, качество (WER на глаз), размер модели.
- Целевой порог: распознавание 5-сек аудио < 1 сек на машине
  разработки.
- Фиксируем модель в `decisions.md`.

### 0.2 Замер TTS (Silero vs Piper)
- Silero: `pip install silero`, генерация en-фразы, замер латентности
  первой генерации и последующих, качество на слух.
- Piper: установка, en_US-голос, те же замеры.
- Критерии: латентность первой генерации < 2 сек, качество en-голоса
  приемлемое для A1-A2 (понятно, не робот).
- Фиксируем TTS-движок.

### 0.3 Замер LLM (ollama cloud)
- Список доступных моделей — узнать из окружения / провайдера.
- Для каждой кандидатной модели прогнать 2 теста:
  - **Диалог-тест**: системный промпт (персонаж Emma, A1-A2, тема
    "My family"), реплика пользователя "I have sister. She live in
    Moscow." → оценить: держит ли уровень, echo-коррекция, длина
    реплики, скорость (TTFB, время до завершения).
  - **Оценка-тест**: промпт с историей из 6 реплик, запрос радара +
    ошибки + новые слова в JSON → оценить структуру вывода, стабильность
    JSON, качество разбора.
- Кандидаты на оценку: смотреть среди предоставленных ollama cloud
  моделей (предпочтение моделям с хорошим следованием инструкциям и
  поддержкой системного промпта).
- Решаем: одна модель на всё, или диалог=быстрая + оценка=умная.
- Фиксируем в `decisions.md`: имя модели(ей), системные промпты
  (черновики), формат JSON для оценки.

### 0.4 Артефакты этапа 0
- `docs/decisions.md` — все зафиксированные решения.
- `scripts/bench_stt.py`, `scripts/bench_tts.py`,
  `scripts/bench_llm.py` — скрипты замеров (оставляем в репо).
- `docs/prompts/` — черновики системных промптов для каждого персонажа
  и для evaluator.

### 0.5 Критерии перехода к этапу 1
- STT-модель выбрана и замерена.
- TTS-движок выбран и замерен.
- LLM-модель(и) выбрана, промпты набросаны, JSON-схема оценки
  зафиксирована.

---

## Этап 1 — Скелет проекта и рабочий текстовый диалог

**Цель:** end-to-end текстовый диалог с одним персонажем и одной
темой, без голоса, без оценки, без БД. Подтверждаем архитектуру.

### 1.1 Структура проекта
```
ai-tutor/
  backend/
    app/
      main.py              # FastAPI app, роутеры
      config.py            # настройки (модели, пути, ollama url)
      schemas.py           # Pydantic-модели запросов/ответов
      llm/
        client.py          # клиент ollama cloud (httpx)
        prompts.py         # системные промпты персонажей
      dialog/
        manager.py         # сборка контекста, вызов LLM, echo-коррекция
      routers/
        dialog.py          # POST /api/dialog/message
        health.py          # GET /api/health
    tests/
      test_dialog_manager.py
    pyproject.toml         # зависимости (uv или poetry)
  frontend/
    src/
      App.tsx
      main.tsx
      components/
        Chat.tsx           # чат-окно
        MessageInput.tsx   # текстовый ввод
      api/
        client.ts          # fetch-обёртка
    package.json
    vite.config.ts
  docs/
    spec.md
    plan.md
    decisions.md
    prompts/
```

### 1.2 Бэкенд — задача за задачей
1. `pyproject.toml`: fastapi, uvicorn, httpx, pydantic,
   python-dotenv. Менеджер пакетов — **uv** (быстрый, современный).
2. `config.py`: чтение из `.env` — `OLLAMA_BASE_URL`,
   `OLLAMA_MODEL`, `WHISPER_MODEL`.
3. `llm/client.py`: `async def chat(messages: list[dict]) -> str` —
   вызов ollama cloud через httpx, обработка ошибок, таймаут.
4. `llm/prompts.py`: системный промпт для Emma (free talk, тема
  "My family", A1-A2, echo-коррекция критичных ошибок, короткие
  реплики).
5. `dialog/manager.py`:
   - `class DialogManager` — держит историю сессии in-memory.
   - `async def respond(user_text: str, session_id: str) -> str` —
     собирает messages = [system] + history + [user], вызывает LLM,
     добавляет реплики в историю, возвращает ответ.
   - in-memory `dict[session_id -> list[dict]]`.
6. `routers/dialog.py`: `POST /api/dialog/message` —
   `{session_id, text}` → `{reply, session_id}`.
7. `routers/health.py`: `GET /api/health` → `{status: "ok"}`.
8. `main.py`: подключение роутеров, CORS для localhost:5173.
9. Unit-тесты: `test_dialog_manager.py` — мок LLM-клиента, проверка
   сборки контекста и обновления истории. `test_health.py`.

### 1.3 Фронтенд — задача за задачей
1. `npm create vite@latest frontend -- --template react-ts`.
2. Базовые компоненты: `App.tsx` (состояние — список сообщений),
   `Chat.tsx` (рендер сообщений), `MessageInput.tsx` (textarea +
   кнопка отправки).
3. `api/client.ts`: `sendMessage(text, sessionId)` → POST на
   `http://localhost:8000/api/dialog/message`.
4. Связка: ввод → запрос → ответ → добавление в чат.
5. Простой sessionId (uuid при загрузке страницы).

### 1.4 Критерии готовности этапа 1
- Запускаем `uvicorn` + `vite dev`, пишу текст "I have sister",
  получаю ответ Emma в стиле A1-A2, история хранится в сессии.
- Unit-тесты dialog manager зелёные.

---

## Этап 2 — Голосовой ввод и вывод (push-to-talk)

**Цель:** к текстовому диалогу добавляем запись голоса → STT →
ответ → TTS → воспроизведение.

### 2.1 Бэкенд — STT
1. Зависимости: `faster-whisper`.
2. `app/stt/transcriber.py`:
   - `class WhisperTranscriber` — загружает модель при старте
     (один экземпляр, переиспользуется).
   - `async def transcribe(audio_bytes: bytes) -> str` —
     конвертация webm/opus → wav (через `av` или `pydub`),
     распознавание, возврат текста.
3. `routers/stt.py`: `POST /api/stt` — multipart `audio` →
   `{text}`.

### 2.2 Бэкенд — TTS
1. Зависимости: Silero (`silero`) или Piper (по решению этапа 0).
2. `app/ttssynth/synth.py`:
   - `class TTSSynthesizer` — загружает модель/голос при старте.
   - `async def synthesize(text: str) -> bytes` — возвращает
     WAV/MP3 байты.
3. `routers/tts.py`: `POST /api/tts` — `{text}` → audio-ответ
  (StreamingResponse или `audio/wav`).

### 2.3 Бэкенд — объединённый голосовой эндпоинт
- `routers/dialog.py`: `POST /api/dialog/voice` — multipart `audio`
  + `session_id` → STT → dialog manager → TTS →
  `StreamingResponse(audio)` + заголовок `X-Transcript-User` /
  `X-Transcript-Teacher` (или JSON-обёртка).
- Альтернатива: возвращать JSON `{user_text, reply_text,
  audio_url}` + отдельный `GET /api/audio/{id}`. Выбрать проще
  для фронта — склоняюсь к JSON + audio_url.

### 2.4 Фронтенд — запись
1. `hooks/useRecorder.ts` — MediaRecorder API:
   - `start()` — `getUserMedia({audio})`, старт записи, копим
     chunks.
   - `stop()` — собираем Blob (webm/opus), возвращаем.
2. `components/PushToTalkButton.tsx`:
   - press-and-hold (mousedown/touchstart → start, mouseup → stop).
   - визуальные состояния: idle / recording / processing.
3. Интеграция в `App.tsx`:
   - push-to-talk → Blob → POST `/api/dialog/voice` →
     `user_text` в чат + `reply_text` в чат + воспроизведение
     `audio_url` через `<audio>`.
4. Переключатель «голос / текст» — определяет, что показывать:
   push-to-talk кнопку или текстовый ввод. Можно показывать оба.

### 2.5 Критерии готовности этапа 2
- Удерживаю кнопку → говорю "I have sister" → отпускаю →
  в чате появляется мой текст (распознанный) + ответ Emma текстом
  + звучит озвучка ответа.
- Текстовый ввод тоже работает.
- Unit-тесты STT/TTS можно пропустить (зависят от моделей), но
  smoke-тест: `POST /api/dialog/voice` возвращает 200.

---

## Этап 3 — Каталог тем, персонажи и все режимы

**Цель:** пользователь выбирает режим и тему из каталога,
получает нужного персонажа и системный промпт.

### 3.1 Каталог (данные)
- `app/catalog/topics.py` — список тем, структура:
  ```python
  @dataclass
  class Topic:
      id: str
      mode: Literal["free_talk", "role_play", "description", "grammar"]
      title_ru: str
      title_en: str
      description_ru: str
      starter_en: str        # первая реплика учителя
      target_grammar: str | None
      character: str          # "emma" | "tom" | "grace"
  ```
- Заполнить начальный набор из spec.md (раздел 8).
- `routers/catalog.py`: `GET /api/catalog` → список тем.

### 3.2 Персонажи и промпты
- `app/llm/prompts.py` — системные промпты для Emma, Tom, Grace.
  Каждый промпт параметризуется: тема, целевая грамматика (если
  grammar-режим), стартовая реплика.
- Структура промпта (черновик):
  ```
  You are {name}, an English teacher for A1-A2 learners.
  Mode: {mode}. Topic: {topic_en}.
  Rules:
  - Speak only English. Keep replies to 1-3 sentences.
  - Vocabulary and grammar at A1-A2 level.
  - If the learner makes a critical error that breaks meaning,
    naturally echo the correct version in your reply.
  - Do not explicitly correct; do not list rules.
  - {mode-specific instructions}
  Start the conversation with: "{starter_en}"
  ```
- Mode-specific:
  - role_play: "You are playing the role of {role}. Stay in
    character. Guide the situation to a natural conclusion."
  - grammar: "Focus the conversation on {target_grammar}. Ask
    questions that prompt the learner to use this structure. Praise
    correct usage naturally."
  - description: "Ask follow-up questions to help the learner
    expand: who, what, where, when, why."

### 3.3 Dialog manager — поддержка сессий с темой
- `DialogManager` расширяется: сессия хранит не только историю, но
  и `topic_id`, `character`, `mode`.
- `start_session(topic_id) -> session_id` — собирает системный
  промпт, добавляет starter как первое сообщение ассистента.
- `respond(session_id, user_text)` — использует контекст сессии.

### 3.4 Фронтенд — экран выбора
1. `pages/HomePage.tsx` — сетка карточек тем из `GET /api/catalog`,
   фильтр по режиму (tabs: Free talk / Role-play / Description /
   Grammar).
2. Клик по карточке → `POST /api/dialog/start {topic_id}` →
   `session_id` + starter → переход на `SessionPage`.
3. `pages/SessionPage.tsx` — чат + push-to-talk + переключатель
   голос/текст + таймер (отсчёт с 0, мягкое предложение завершить
   на 4 мин) + кнопка «Завершить».

### 3.5 Критерии готовности этапа 3
- На главной вижу каталог, фильтрую по режимам.
- Выбираю "Café" (role-play) → Том встречает первой репликой
  "Welcome! Are you ready to order?" → диалог идёт в характере
  официанта.
- Выбираю grammar "Past Simple" → Grace задаёт вопросы,
  провоцирующие Past Simple.
- Все 4 режима работают, 3 персонажа отличимы по стилю.

---

## Этап 4 — Завершение сессии, оценка (радар) и история

**Цель:** по завершении — оценка по радару + ошибки + новые слова,
сохранение в SQLite, экран результатов, экран истории.

### 4.1 База данных
- Зависимости: `sqlmodel`, `aiosqlite`.
- `app/db/database.py` — init, сессия-фабрика.
- `app/db/models.py`:
  - `Session` — id, created_at, topic_id, mode, character,
    duration_sec, radar_json.
  - `Message` — id, session_id, role, text, created_at.
  - `Error` — id, session_id, type, original, correction, note.
  - `NewWord` — id, session_id, word, translation.
- При старте сессии — запись в `Session`, при каждом сообщении —
  в `Message`.

### 4.2 Evaluator
- `app/evaluator/evaluator.py`:
  - `async def evaluate(messages: list[dict]) -> EvaluationResult`.
  - Промпт (черновик из этапа 0): передаём всю историю, просим
    вернуть JSON:
    ```json
    {
      "radar": {
        "vocabulary": 0-100,
        "grammar": 0-100,
        "fluency": 0-100,
        "comprehension": 0-100
      },
      "errors": [
        {"type": "grammar", "original": "...", "correction": "...",
         "note": "короткое объяснение на русском"}
      ],
      "new_words": [
        {"word": "...", "translation": "..."}
      ],
      "comment": "1-2 предложения на русском"
    }
    ```
  - Валидация JSON (pydantic-схема `EvaluationResult`), ретрай
    при невалидном (1 повтор с уточнением промпта).
- `routers/dialog.py`: `POST /api/dialog/end {session_id}` →
  вызов evaluator → сохранение в БД → возврат `EvaluationResult`.

### 4.3 Фронтенд — экран результатов
1. `pages/ResultPage.tsx`:
   - Радар: `recharts` (RadarChart) по 4 осям.
   - Список ошибок: таблица (тип | было | стало | объяснение).
   - Новые слова: список (word — translation).
   - Комментарий учителя.
   - Кнопки «Повторить» / «На главную».
2. При нажатии «Завершить» в `SessionPage` → `POST /api/dialog/end`
   → переход на `ResultPage` с данными.

### 4.4 Фронтенд — экран истории
1. `pages/HistoryPage.tsx` — список сессий (дата, режим, тема,
   радар-мини, длительность) из `GET /api/sessions`.
2. Клик → `SessionDetailPage` — полный диалог + оценка.
3. На главной — накопительная статистика: кол-во сессий, общее
   время, мини-график динамики среднего радара по неделям
   (`recharts` LineChart).

### 4.5 API дополнения
- `GET /api/sessions` — список (с пагинацией, последние 50).
- `GET /api/sessions/{id}` — сессия с сообщениями, ошибами, словами,
  радаром.
- `GET /api/stats/summary` — общая статистика + недельный ряд.

### 4.6 Критерии готовности этапа 4
- Провожу сессию → «Завершить» → вижу радар + ошибки с
  объяснениями на русском + новые слова + комментарий.
- Перезагружаю страницу → сессия в истории, могу открыть и
  посмотреть диалог.
- На главной — статистика обновилась.

---

## Этап 5 — Полировка и DX

**Цель:** довести до состояния «приятно пользоваться каждый день».

### 5.1 UX-доработки
- Мягкое предложение завершить на ~4 мин: учитель сам говорит
  "Let's wrap up…" — тригерится на бэкенде по таймеру сессии
  (прокидываем в системный промпт флаг wrap_up, или отдельная
  реплика-инжект).
- Визуальная индикация состояний: запись / распознавание /
  думает / озвучка — на кнопке push-to-talk.
- Автоскролл чата.
- Темизация (тёмная/светлая) — опционально.

### 5.2 Стабильность
- Обработка ошибок: LLM недоступен → понятное сообщение в чат.
- Таймауты на все внешние вызовы (LLM, STT, TTS).
- Ретрай для evaluator при невалидном JSON (уже в 4.2).
- Ограничение длины истории в промпт (последние N реплик, чтобы
  не переполнять контекст).

> Отложенные оптимизации и улучшения вынесены в `docs/todo.md`
> (streaming LLM, предзагрузка воркеров, VAD, Whisper base и др.)

### 5.3 DX и запуск
- `Makefile` или `just`-файл: `make dev` → поднимает бэкенд и
  фронтенд параллельно.
- `backend/.env.example` с примерами переменных.
- `README.md` — инструкции: установка uv, установка зависимостей,
  запуск ollama cloud (ссылка/токен), `make dev`.
- `scripts/bench_*.py` — оставлены из этапа 0, описаны в README.

### 5.4 Тесты
- Unit: `test_dialog_manager.py`, `test_evaluator.py` (мок LLM,
  проверка парсинга JSON, ретрая), `test_catalog.py`.
- Smoke: `scripts/smoke_test.py` — поднимает тестовую сессию,
  прогоняет текстовую реплику, проверяет ответ; опционально
  голосовую с заранее записанным аудио.

### 5.5 Критерии готовности этапа 5
- `make dev` поднимает всё одной командой.
- README достаточен, чтобы другой человек запустил проект.
- Smoke-тест проходит.
- Пользовательский путь «выбрал тему → проговорил → получил
  оценку → увидел в истории» работает без ошибок.

---

## Сводка по этапам

| Этап | Результат | Ключевой артефакт |
|------|-----------|-------------------|
| 0 | Замеры, выбор моделей | `docs/decisions.md`, bench-скрипты |
| 1 | Текстовый диалог, 1 тема | FastAPI + React скелет, chat работает |
| 2 | Голос push-to-talk | STT + TTS, голосовой диалог |
| 3 | Каталог, 4 режима, 3 персонажа | Выбор темы, все режимы |
| 4 | Оценка, БД, история | Радар, ошибки, история сессий |
| 5 | Полировка, запуск, тесты | make dev, README, smoke-тест |

## Зависимости между этапами

```
0 ─► 1 ─► 2 ─► 3 ─► 4 ─► 5
       (1 можно показывать без 2-5)
            (2 можно показывать без 3-5)
                 (3 расширяет 1-2)
                      (4 требует 3)
```

## Оценка трудозатрат (грубая, ориентировочно)

| Этап | Объём работы |
|------|--------------|
| 0 | 0.5–1 день |
| 1 | 1–2 дня |
| 2 | 2–3 дня |
| 3 | 2–3 дня |
| 4 | 3–4 дня |
| 5 | 1–2 дня |
| **Итого** | **~10–15 дней** при неполной занятости |

## Открытые вопросы (на этап 0)

- Полный список моделей ollama cloud — нужно получить из окружения.
- Какой формат аудио от браузера (webm/opus) и нужна ли конвертация
  в wav для faster-whisper (вероятно да — через `av` или `pydub`).
- Лимиты ollama cloud: rate limit, максимальный контекст —
  проверить и заложить в обрезку истории.
- Silero vs Piper: если качество Silero en-голоса устраивает —
  берём его (проще установка через pip); если нет — Piper.