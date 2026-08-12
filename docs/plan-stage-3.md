# Этап 3 — Детальный план реализации
# Каталог тем, персонажи, все режимы, SQLite

## Зафиксированные решения

| Параметр | Решение |
|----------|---------|
| Навигация | React Router (react-router-dom) |
| Старт сессии | `POST /api/dialog/start {topic_id}` → `{session_id, starter}` |
| Starter реплика | LLM генерирует (вызов с пустым user-сообщением) |
| Завершение | Кнопка «Завершить» → возврат на главную, без оценки |
| Каталог тем | Python dataclass в `app/catalog/topics.py` |
| Фильтр режимов | Tabs сверху (All / Free talk / Role-play / Description / Grammar) |
| Хранилище | SQLite: таблицы sessions + messages (оценки/ошибки — этап 4) |
| Таймер | Фронт-таймер, при ~4 мин — LLM инжект с флагом wrap_up |
| Persist сессии | SQLite, при перезагрузке — продолжить |

---

## Структура проекта (новые/изменённые файлы)

```
backend/
  app/
    catalog/
      __init__.py
      topics.py             # НОВОЕ — каталог тем (dataclass)
    db/
      __init__.py
      database.py           # НОВОЕ — SQLite init, сессия
      models.py             # НОВОЕ — Session, Message модели
    dialog/
      manager.py            # ИЗМЕНЕНО — start_session(topic_id), SQLite persist
    llm/
      prompts.py            # ИЗМЕНЕНО — 3 персонажа, параметризованные промпты
    routers/
      catalog.py            # НОВОЕ — GET /api/catalog
      dialog.py             # ИЗМЕНЕНО — POST /api/dialog/start, об persist
      sessions.py           # НОВОЕ — GET /api/sessions, GET /api/sessions/{id}
    schemas.py              # ИЗМЕНЕНО — новые схемы
    main.py                 # ИЗМЕНЕНО — init DB, новые роутеры
  pyproject.toml            # ИЗМЕНЕНО — +sqlmodel, +aiosqlite
  tests/
    test_catalog.py         # НОВОЕ
    test_dialog_start.py    # НОВОЕ

frontend/
  src/
    pages/
      HomePage.tsx          # НОВОЕ — каталог тем, фильтр, выбор
      SessionPage.tsx       # НОВОЕ — чат + push-to-talk + таймер + завершить
    components/
      TopicCard.tsx         # НОВОЕ — карточка темы
      ModeTabs.tsx          # НОВОЕ — tabs фильтра режимов
      SessionTimer.tsx      # НОВОЕ — отсчёт времени
    api/
      client.ts             # ИЗМЕНЕНО — +startSession, +getCatalog, +getSessions
    App.tsx                 # ИЗМЕНЕНО — Router с двумя маршрутами
    types.ts                # ИЗМЕНЕНО — +Topic, +SessionInfo
  package.json             # ИЗМЕНЕНО — +react-router-dom
```

---

## Шаг 1 — Зависимости и SQLite

### 1.1 Бэкенд зависимости
- `uv add sqlmodel aiosqlite`
- SQLite файл: `backend/data/tutor.db` (создаётся автоматически, `.gitignore` + `data/`)

### 1.2 db/models.py
```python
from sqlmodel import SQLModel, Field, Column
from datetime import datetime

class Session(SQLModel, table=True):
    id: str = Field(primary_key=True)          # session_id (uuid)
    topic_id: str
    mode: str                                   # free_talk | role_play | description | grammar
    character: str                              # emma | tom | grace
    created_at: datetime = Field(default_factory=datetime.utcnow)
    duration_sec: int = 0                       # обновляется при завершении

class Message(SQLModel, table=True):
    id: int = Field(primary_key=True, autoincrement=True)
    session_id: str = Field(foreign_key="session.id")
    role: str                                   # system | user | assistant
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
```

### 1.3 db/database.py
- `async def init_db()` — создаёт таблицы при старте
- `async def get_session() -> AsyncSession` — фабрика сессий
- Использует `aiosqlite` через `sqlmodel` async

### 1.4 main.py — init DB в lifespan
```python
async def lifespan(app):
    await init_db()
    # ... остальное
```

### 1.5 Проверка
- `python -c "from app.db.database import init_db; asyncio.run(init_db())"` — создаёт `data/tutor.db`

---

## Шаг 2 — Каталог тем

### 2.1 catalog/topics.py
```python
from dataclasses import dataclass
from typing import Literal

@dataclass
class Topic:
    id: str
    mode: Literal["free_talk", "role_play", "description", "grammar"]
    title_ru: str
    title_en: str
    description_ru: str
    character: str        # "emma" | "tom" | "grace"
    target_grammar: str | None = None

# Начальный набор (24 темы)
TOPICS: list[Topic] = [
    # Free talk (Emma) — 6
    Topic("ft_family", "free_talk", "Моя семья", "My family", "Поговорите о вашей семье", "emma"),
    Topic("ft_job", "free_talk", "Моя работа", "My job", "Расскажите о вашей работе", "emma"),
    Topic("ft_food", "free_talk", "Еда", "Food I like", "Любимая еда и рестораны", "emma"),
    Topic("ft_home", "free_talk", "Мой дом", "My home", "Описание вашего дома", "emma"),
    Topic("ft_hobbies", "free_talk", "Хобби", "My hobbies", "Ваши увлечения", "emma"),
    Topic("ft_weather", "free_talk", "Погода", "Weather & seasons", "Поговорите о погоде", "emma"),
    # Role-play (Tom) — 7
    Topic("rp_cafe", "role_play", "Кафе", "Café", "Закажите еду в кафе", "tom"),
    Topic("rp_airport", "role_play", "Аэропорт", "Airport", "Регистрация на рейс", "tom"),
    Topic("rp_hotel", "role_play", "Отель", "Hotel", "Заселение в отель", "tom"),
    Topic("rp_shop", "role_play", "Магазин", "Shop", "Покупка одежды", "tom"),
    Topic("rp_doctor", "role_play", "У врача", "Doctor", "Приём у врача", "tom"),
    Topic("rp_directions", "role_play", "Дорога", "Directions", "Как дойти до места", "tom"),
    Topic("rp_bank", "role_play", "Банк", "Bank", "Открытие счёта", "tom"),
    # Description (Emma) — 5
    Topic("desc_day", "description", "Мой день", "My day", "Расскажите про ваш день", "emma"),
    Topic("desc_room", "description", "Моя комната", "My room", "Опишите вашу комнату", "emma"),
    Topic("desc_weekend", "description", "Выходные", "Last weekend", "Что вы делали в выходные", "emma"),
    Topic("desc_friend", "description", "Лучший друг", "My best friend", "Расскажите о друге", "emma"),
    Topic("desc_city", "description", "Мой город", "My city", "Опишите ваш город", "emma"),
    # Grammar (Grace) — 6
    Topic("gr_present", "grammar", "Present Simple", "Present Simple", "Тренировка Present Simple", "grace", "Present Simple"),
    Topic("gr_past", "grammar", "Past Simple", "Past Simple", "Тренировка Past Simple", "grace", "Past Simple"),
    Topic("gr_there_is", "grammar", "There is/are", "There is/are", "Тренировка there is/are", "grace", "there is/are"),
    Topic("gr_can", "grammar", "Can/can't", "Can/can't", "Тренировка can/can't", "grace", "can/can't"),
    Topic("gr_comparatives", "grammar", "Сравнения", "Comparatives", "Тренировка сравнительных", "grace", "comparatives"),
    Topic("gr_going_to", "grammar", "Going to / will", "Going to / will", "Тренировка going to / will", "grace", "going to / will"),
]
```

### 2.2 routers/catalog.py
- `GET /api/catalog` → `{"topics": [Topic...]}` (все темы)
- `GET /api/catalog?mode=role_play` → фильтр по режиму (опционально, фронт может фильтровать сам)

### 2.3 Тест test_catalog.py
- Все 24 темы присутствуют
- Каждый mode имеет ожидаемое количество тем
- Каждый character соответствует mode (emma → free_talk/description, tom → role_play, grace → grammar)

---

## Шаг 3 — Персонажи и промпты

### 3.1 llm/prompts.py — 3 персонажа
```python
CHARACTERS = {
    "emma": {
        "name": "Emma",
        "style": "a friendly, warm English teacher",
        "personality": "soft, supportive, speaks slowly, repeats when needed",
    },
    "tom": {
        "name": "Tom",
        "style": "a casual conversation partner",
        "personality": "plays roles, stays in character, politely redirects",
    },
    "grace": {
        "name": "Grace",
        "style": "a focused grammar coach",
        "personality": "methodical, guides to target structure, praises correct usage",
    },
}

MODE_INSTRUCTIONS = {
    "free_talk": "Have a natural conversation about the topic. Ask follow-up questions.",
    "role_play": "You are playing the role described by the topic. Stay in character. Guide the situation to a natural conclusion.",
    "description": "Ask the learner to describe the topic. Use follow-up questions: who, what, where, when, why.",
    "grammar": "Focus the conversation on {target_grammar}. Ask questions that prompt the learner to use this structure. Praise correct usage naturally.",
}

def build_system_prompt(character, mode, topic_en, target_grammar=None) -> str:
    char = CHARACTERS[character]
    mode_instr = MODE_INSTRUCTIONS[mode]
    if mode == "grammar":
        mode_instr = mode_instr.format(target_grammar=target_grammar)
    return f"""You are {char["name"]}, {char["style"]} for beginners (A1-A2).
{char["personality"]}.
Mode: {mode}. Topic: {topic_en}.
{mode_instr}

Rules:
- Speak only English.
- Keep your replies short: 1-3 sentences.
- Use simple vocabulary and grammar (A1-A2 level).
- If the learner makes a critical error that breaks meaning, naturally echo the correct version. Do NOT explicitly correct.
- Be warm, encouraging, and ask follow-up questions.
- Do NOT use Russian. Do NOT explain grammar rules.
- Do NOT use markdown formatting. Plain text only.
"""
```

### 3.2 Проверка
- Unit-тест: `build_system_prompt("emma", "free_talk", "My family")` содержит "Emma", "A1-A2", "My family"
- `build_system_prompt("grace", "grammar", "Past Simple", "Past Simple")` содержит "Past Simple", "Grace"

---

## Шаг 4 — Dialog Manager + SQLite persist

### 4.1 dialog/manager.py — изменения
- `start_session(session_id, topic_id)` — находит Topic в каталоге, строит промпт через `build_system_prompt`, сохраняет Session в SQLite
- `respond_text(session_id, user_text)` — сохраняет каждое сообщение в SQLite (user + assistant)
- `_ensure_session` — если сессии нет in-memory, пытается загрузить из SQLite (для перезагрузки страницы)
- `inject_wrap_up(session_id)` — добавляет в историю system-сообщение "The session is ending soon. Wrap up naturally." (для таймера)

### 4.2 Сохранение в SQLite
- При `start_session` — INSERT в `sessions`
- При каждом `respond_text` — INSERT user message, потом INSERT assistant message
- In-memory история остаётся для контекста LLM, SQLite — для persist

### 4.3 Загрузка из SQLite
- `_ensure_session(session_id)`:
  1. Проверить in-memory — если есть, вернуть
  2. Загрузить из SQLite — если есть, восстановить in-memory историю
  3. Если нет нигде — ошибка (session_id должен быть создан через /dialog/start)

### 4.4 Тесты
- `test_start_session_creates_db_record` — после start_session в БД есть запись
- `test_respond_text_persists_messages` — после respond_text в БД 2+ сообщения
- `test_load_session_from_db` — после перезапуска in-memory, сессия восстанавливается

---

## Шаг 5 — API эндпоинты

### 5.1 POST /api/dialog/start
```
Request: {topic_id: str}
Response: {session_id: str, starter: str, topic: Topic}
```
- Найти Topic в каталоге (404 если нет)
- Сгенерировать session_id (uuid4)
- `dialog.start_session(session_id, topic_id)` — строит промпт, сохраняет в БД
- Вызвать LLM с системным промптом + пустым user-сообщением (или "Hello") → starter
- Сохранить starter как assistant-сообщение в БД
- Вернуть session_id + starter + topic

### 5.2 POST /api/dialog/message (существующий, обновить)
- Добавить проверку что сессия существует (если нет — 404, а не авто-создание)
- Сохранять сообщения в SQLite

### 5.3 POST /api/dialog/voice (существующий, обновить)
- Та же проверка сессии
- Сохранять сообщения в SQLite

### 5.4 GET /api/sessions
- Список последних 50 сессий (id, topic_id, mode, character, created_at, duration_sec)
- Из SQLite

### 5.5 GET /api/sessions/{id}
- Сессия + все сообщения
- Из SQLite

### 5.6 GET /api/catalog (из шага 2.2)

### 5.7 Схемы (schemas.py)
```python
class StartSessionRequest(BaseModel):
    topic_id: str

class StartSessionResponse(BaseModel):
    session_id: str
    starter: str
    topic: TopicSchema

class TopicSchema(BaseModel):
    id: str
    mode: str
    title_ru: str
    title_en: str
    description_ru: str
    character: str
    target_grammar: str | None = None

class SessionInfo(BaseModel):
    id: str
    topic_id: str
    mode: str
    character: str
    created_at: datetime
    duration_sec: int

class SessionDetail(BaseModel):
    session: SessionInfo
    messages: list[MessageSchema]

class MessageSchema(BaseModel):
    role: str
    content: str
    created_at: datetime
```

---

## Шаг 6 — Фронтенд: React Router и экраны

### 6.1 Установка
- `npm install react-router-dom`

### 6.2 App.tsx — Router
```tsx
<BrowserRouter>
  <Routes>
    <Route path="/" element={<HomePage />} />
    <Route path="/session/:sessionId" element={<SessionPage />} />
  </Routes>
</BrowserRouter>
```

### 6.3 pages/HomePage.tsx
- `GET /api/catalog` → список тем
- `ModeTabs` — фильтр: All / Free talk / Role-play / Description / Grammar
- `TopicCard` — карточка: title_ru, description_ru, character badge
- Клик → `POST /api/dialog/start {topic_id}` → `navigate(/session/${session_id})` + передать starter через state

### 6.4 pages/SessionPage.tsx
- Параметр: `sessionId` из URL
- Загрузить starter (из state или `GET /api/sessions/{id}`)
- Чат (как сейчас, вынести в SessionPage)
- Push-to-talk + ModeToggle (как сейчас)
- `SessionTimer` — отсчёт с 0, при ~4 мин — `POST /api/dialog/message` с флагом wrap_up (или спец endpoint)
- Кнопка «Завершить» → `navigate("/")`
- При перезагрузке — `GET /api/sessions/{id}` → восстановить чат

### 6.5 components/TopicCard.tsx
- Props: topic, onClick
- Стили: карточка с режимом, персонажем, описанием

### 6.6 components/ModeTabs.tsx
- Props: activeMode, onChange
- Tabs: All / Free talk / Role-play / Description / Grammar

### 6.7 components/SessionTimer.tsx
- Props: sessionId, onWrapUp
- Отсчёт с 0, при 4 мин — триггер onWrapUp (отправляет wrap_up запрос)
- Отображение: "0:00" → "4:00"

### 6.8 api/client.ts — новые методы
- `getCatalog()` → GET /api/catalog
- `startSession(topicId)` → POST /api/dialog/start
- `getSessions()` → GET /api/sessions
- `getSessionDetail(id)` → GET /api/sessions/{id}

### 6.9 types.ts — новые типы
```typescript
interface Topic {
  id: string
  mode: 'free_talk' | 'role_play' | 'description' | 'grammar'
  title_ru: string
  title_en: string
  description_ru: string
  character: 'emma' | 'tom' | 'grace'
  target_grammar?: string | null
}

interface StartSessionResponse {
  session_id: string
  starter: string
  topic: Topic
}

interface SessionInfo {
  id: string
  topic_id: string
  mode: string
  character: string
  created_at: string
  duration_sec: number
}
```

---

## Шаг 7 — Таймер и wrap-up

### 7.1 SessionTimer.tsx
- `useEffect` с `setInterval` — отсчёт каждую секунду
- При `elapsed >= 240` (4 мин) — вызов `onWrapUp()`
- `onWrapUp` → `POST /api/dialog/message` с `wrap_up: true` (или отдельный `POST /api/dialog/wrap-up`)

### 7.2 Бэкенд wrap-up
- `POST /api/dialog/wrap-up {session_id}` — добавляет в историю system-сообщение:
  "The session is ending soon. Wrap up the conversation naturally. Say goodbye."
- Вызывает LLM → возвращает прощальную реплику
- Фронт показывает её в чате

---

## Шаг 8 — Тесты

### 8.1 Backend unit-тесты
- `test_catalog.py` — 24 темы, структура, соответствие character↔mode
- `test_dialog_start.py` — старт сессии, проверка БД, starter не пустой
- `test_prompts.py` — build_system_prompt для каждого персонажа и режима
- Существующие тесты — обновить (DialogManager API изменился)

### 8.2 Smoke-проверка
- `make smoke` — обновить: старт сессии через API, выбор темы, проверка диалога
- Полный путь: catalog → start → message → voice → wrap-up → end

---

## Шаг 9 — Миграция существующего кода

### 9.1 Что меняется в существующих файлах
- `dialog/manager.py` — `start_session` принимает `topic_id` вместо `topic` строки, сохраняет в SQLite
- `routers/dialog.py` — `POST /dialog/message` и `/dialog/voice` проверяют существование сессии (404 если нет)
- `App.tsx` — разбивается на HomePage + SessionPage, добавляется Router
- `api/client.ts` — новые методы, sendText/sendVoice проверяют session_id
- `types.ts` — новые типы
- `prompts.py` — `emma_system_prompt` заменяется на `build_system_prompt`

### 9.2 Что удаляется
- `STARTER_REPLY` в prompts.py (LLM генерирует)
- Захардкоженный topic "My family" в DialogManager
- session_id из localStorage (теперь из URL /session/:sessionId)

---

## Критерии готовности

- [ ] `GET /api/catalog` возвращает 24 темы
- [ ] `POST /api/dialog/start {topic_id}` создаёт сессию в SQLite, возвращает starter
- [ ] HomePage показывает каталог с фильтром по 4 режимам
- [ ] Клик по теме → переход на SessionPage, Emma/Tom/Grace встречает starter
- [ ] Текстовый и голосовой диалог работают с выбранным персонажем
- [ ] Переключение текст/голос работает
- [ ] Таймер отсчитывает время, при 4 мин — wrap-up реплика от учителя
- [ ] Кнопка «Завершить» → возврат на главную
- [ ] Перезагрузка страницы сессии — диалог восстанавливается из SQLite
- [ ] `GET /api/sessions` — список прошлых сессий
- [ ] Unit-тесты: catalog, prompts, dialog_start — зелёные
- [ ] Smoke-тест проходит

---

## Оценка трудозатрат

| Шаг | Объём |
|-----|-------|
| 1. SQLite + модели | 0.5 дня |
| 2. Каталог тем | 0.5 дня |
| 3. Персонажи и промпты | 0.5 дня |
| 4. Dialog Manager + persist | 1 день |
| 5. API эндпоинты | 0.5 дня |
| 6. Фронтенд: Router + экраны | 1–1.5 дня |
| 7. Таймер и wrap-up | 0.5 дня |
| 8. Тесты | 0.5 дня |
| 9. Миграция | 0.5 дня |
| **Итого** | **~5–6 дней** |

---

## Риски

| Риск | Митигация |
|------|-----------|
| SQLite миграции при изменении схемы | Простая схема, при изменении — пересоздать БД (данные MVP не критичны) |
| LLM генерирует starter медленно (2 сек) | Показать "loading" на карточке при клике |
| Восстановление сессии из SQLite — рассинхрон с in-memory | Загружать всю историю из БД при _ensure_session |
| React Router SSR/CSR | Только CSR (Vite SPA), нет проблем |
| Персонажи не отличаются по стилю | Тестировать промпты вручную, корректировать personality описания |