# Этап 4 — Детальный план реализации
# Оценка (радар), ошибки, новые слова, история, статистика

## Зафиксированные решения

| Параметр | Решение |
|----------|---------|
| LLM для оценки | deepseek-v4-flash:0731-cloud (та же модель, если JSON плохой — попробуем glm) |
| JSON формат | LLM возвращает чистый JSON, pydantic валидация, ретрай при невалидном |
| Завершение | Кнопка «Завершить» → POST /api/dialog/end → оценка (синхронно) → ResultPage |
| Радар-график | recharts RadarChart по 4 осям |
| История | Отдельная страница /history |
| Статистика | Простые цифры на главной (кол-во сессий, общее время, средний радар) |
| Дубликаты ошибок | Дедупликация (same original+correction = одна запись) |
| Новые слова | LLM определяет из реплик ученика |

---

## Структура проекта (новые/изменённые файлы)

```
backend/
  app/
    db/
      models.py             # ИЗМЕНЕНО — +Error, +NewWord, +radar_json в Session
      database.py           # без изменений
    evaluator/
      __init__.py           # НОВОЕ
      evaluator.py          # НОВОЕ — LLM-оценка диалога
      prompts.py            # НОВОЕ — промпт для evaluator
    dialog/
      manager.py            # ИЗМЕНЕНО — end_session(), обновление duration
    routers/
      dialog.py             # ИЗМЕНЕНО — POST /api/dialog/end
      sessions.py           # ИЗМЕНЕНО — ошибки/слова/радар в ответе
      stats.py              # НОВОЕ — GET /api/stats/summary
    schemas.py              # ИЗМЕНЕНО — +EvaluationResult, +EndSessionResponse
    main.py                 # ИЗМЕНЕНО — +stats роутер
  tests/
    test_evaluator.py       # НОВОЕ
    test_api.py             # ИЗМЕНЕНО — +end, +stats тесты

frontend/
  src/
    pages/
      ResultPage.tsx        # НОВОЕ — радар + ошибки + слова + комментарий
      HistoryPage.tsx       # НОВОЕ — список сессий
    components/
      RadarChart.tsx        # НОВОЕ — recharts RadarChart обёртка
      ErrorTable.tsx        # НОВОЕ — таблица ошибок
      NewWordsList.tsx      # НОВОЕ — список новых слов
      StatsCard.tsx         # НОВОЕ — карточка статистики
    App.tsx                 # ИЗМЕНЕНО — +/history, +/session/:id/result маршруты
    api/client.ts           # ИЗМЕНЕНО — +endSession, +getStats
    types.ts                # ИЗМЕНЕНО — +EvaluationResult, +Stats
  package.json             # ИЗМЕНЕНО — +recharts
```

---

## Шаг 1 — Расширение БД

### 1.1 db/models.py — новые таблицы
```python
class Session(SQLModel, table=True):
    # ... существующие поля ...
    radar_json: str | None = None        # JSON: {vocabulary, grammar, fluency, comprehension}
    comment: str | None = None           # комментарий учителя на русском
    ended_at: datetime | None = None     # когда завершена

class Error(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="session.id")
    type: str          # grammar | vocabulary | pronunciation | word_order
    original: str      # как сказал ученик
    correction: str     # правильный вариант
    note: str          # объяснение на русском

class NewWord(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="session.id")
    word: str
    translation: str   # на русском
```

### 1.2 Миграция
- При `init_db()` SQLModel создаёт новые таблицы автоматически
- Существующая БД: новые колонны в `session` — SQLite добавит если
  `create_all` (может потребоваться удаление старой БД при разработке)
- На этапе разработки — просто удалить `data/tutor.db` при изменении
  схемы

### 1.3 Проверка
- `init_db()` создаёт 4 таблицы: session, message, error, new_word

---

## Шаг 2 — Evaluator

### 2.1 evaluator/prompts.py
```python
EVALUATOR_SYSTEM_PROMPT = """\
You are an English language assessment system. You evaluate a
conversation between a learner (A1-A2 level) and a teacher.

Analyze the learner's messages and return a JSON object with:

1. "radar": scores 0-100 for each skill:
   - "vocabulary": variety and appropriateness of words
   - "grammar": correctness of grammatical structures
   - "fluency": length and coherence of replies, pace
   - "comprehension": how well replies match the teacher's questions

2. "errors": list of errors found in learner's messages:
   - "type": grammar | vocabulary | word_order | pronunciation
   - "original": what the learner said (exact phrase)
   - "correction": the correct version
   - "note": short explanation in Russian

3. "new_words": words the learner used correctly that are useful
   for A1-A2 level:
   - "word": the English word
   - "translation": Russian translation

4. "comment": 1-2 sentences in Russian encouraging the learner

Return ONLY valid JSON, no markdown, no explanation.
"""
```

### 2.2 evaluator/evaluator.py
```python
class EvaluationResult(BaseModel):
    radar: RadarScores
    errors: list[ErrorItem]
    new_words: list[NewWordItem]
    comment: str

class RadarScores(BaseModel):
    vocabulary: int   # 0-100
    grammar: int
    fluency: int
    comprehension: int

class ErrorItem(BaseModel):
    type: str
    original: str
    correction: str
    note: str

class NewWordItem(BaseModel):
    word: str
    translation: str

class Evaluator:
    def __init__(self, llm: OllamaClient, max_retries: int = 1):
        self._llm = llm
        self._max_retries = max_retries

    async def evaluate(self, messages: list[dict]) -> EvaluationResult:
        # Фильтруем только user + assistant (без system)
        dialog = [m for m in messages if m["role"] != "system"]
        user_messages = [m for m in dialog if m["role"] == "user"]
        if not user_messages:
            return EvaluationResult(
                radar=RadarScores(vocabulary=0, grammar=0, fluency=0, comprehension=0),
                errors=[], new_words=[],
                comment="Недостаточно сообщений для оценки."
            )

        prompt = EVALUATOR_SYSTEM_PROMPT + "\\n\\nConversation:\\n"
        for m in dialog:
            role = "Learner" if m["role"] == "user" else "Teacher"
            prompt += f"{role}: {m['content']}\\n"
        prompt += "\\nReturn JSON now."

        for attempt in range(self._max_retries + 1):
            raw = await self._llm.chat([
                {"role": "system", "content": EVALUATOR_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ], temperature=0.3)
            try:
                data = json.loads(raw)
                return EvaluationResult(**data)
            except (json.JSONDecodeError, ValidationError):
                if attempt == self._max_retries:
                    raise
                # retry with stricter prompt
        # unreachable
```

### 2.3 Дедупликация ошибок
- После получения `errors` от LLM — дедупликация:
  ```python
  seen = set()
  unique = []
  for e in errors:
      key = (e.original, e.correction)
      if key not in seen:
          seen.add(key)
          unique.append(e)
  ```

### 2.4 Тесты
- `test_evaluator_parses_valid_json` — мок LLM возвращает валидный JSON →
  EvaluationResult
- `test_evaluator_retries_on_invalid_json` — первый вызов: мусор,
  второй: валидный JSON → EvaluationResult
- `test_evaluator_empty_dialog` — нет user-сообщений → пустая оценка
- `test_evaluator_deduplicates_errors` — два одинаковых → одно

---

## Шаг 3 — Завершение сессии (POST /api/dialog/end)

### 3.1 dialog/manager.py — end_session
```python
async def end_session(self, session_id: str, evaluator: Evaluator) -> EvaluationResult:
    lock = self._ensure_session(session_id)
    async with lock:
        history = self._sessions[session_id]
        result = await evaluator.evaluate(history)
        # Сохранение в БД
        self._save_evaluation_to_db(session_id, result)
        # Обновление duration
        self._update_session_duration(session_id)
        return result
```

### 3.2 routers/dialog.py — POST /api/dialog/end
```
Request: {session_id: str}
Response: EvaluationResult (radar + errors + new_words + comment)
```
- Найти сессию (404 если нет)
- Вызвать evaluator
- Сохранить радар, ошибки, слова в БД
- Вернуть EvaluationResult

### 3.3 Сохранение в БД
- `Session.radar_json` = JSON радара
- `Session.comment` = комментарий
- `Session.ended_at` = now
- `Session.duration_sec` = ended_at - created_at
- `Error` — по одной записи на каждую уникальную ошибку
- `NewWord` — по одной записи на каждое слово

### 3.4 Тесты
- `test_api_dialog_end_returns_evaluation` — после end: радар, ошибки,
  слова, комментарий
- `test_api_dialog_end_persists_to_db` — в БД есть ошибки, слова, радар
- `test_api_dialog_end_unknown_session_404`

---

## Шаг 4 — API: сессии с оценкой и статистика

### 4.1 routers/sessions.py — расширить
- `GET /api/sessions` — добавить `radar_json`, `comment`, `ended_at`
- `GET /api/sessions/{id}` — добавить `errors`, `new_words`, `radar`

### 4.2 routers/stats.py — новый
- `GET /api/stats/summary`:
  ```json
  {
    "total_sessions": 12,
    "total_minutes": 47,
    "avg_radar": {
      "vocabulary": 65,
      "grammar": 70,
      "fluency": 60,
      "comprehension": 75
    }
  }
  ```
- Считается из БД: count sessions, sum duration_sec, avg radar_json

### 4.3 Тесты
- `test_api_stats_summary` — после нескольких сессий — корректные цифры
- `test_api_session_detail_includes_errors_words` — ошибки и слова
  в ответе

---

## Шаг 5 — Фронтенд: ResultPage

### 5.1 Установка recharts
- `npm install recharts`

### 5.2 components/RadarChart.tsx
- Props: `radar: RadarScores`
- recharts RadarChart с 4 осями: vocabulary, grammar, fluency,
  comprehension
- Минимальная стилизация под тёмную тему

### 5.3 components/ErrorTable.tsx
- Props: `errors: ErrorItem[]`
- Таблица: тип (бейдж) | было | стало | объяснение
- Если ошибок нет — "No errors found! Great job!"

### 5.4 components/NewWordsList.tsx
- Props: `words: NewWordItem[]`
- Список: word — translation
- Если пусто — "No new words this session."

### 5.5 pages/ResultPage.tsx
- Получает `EvaluationResult` через location state (от SessionPage)
  или загружает через `GET /api/sessions/{id}` при перезагрузке
- Layout:
  - Радар сверху
  - Комментарий учителя
  - Ошибки (ErrorTable)
  - Новые слова (NewWordsList)
  - Кнопки: «Повторить» (на главную), «Посмотреть диалог» (на
    SessionDetail)

### 5.6 SessionPage — обновить handleEnd
```typescript
const handleEnd = async () => {
  setIsProcessing(true)
  try {
    const result = await endSession(sessionId)
    navigate(`/session/${sessionId}/result`, { state: { result } })
  } catch {
    navigate('/')
  } finally {
    setIsProcessing(false)
  }
}
```

### 5.7 types.ts — новые типы
```typescript
interface RadarScores {
  vocabulary: number
  grammar: number
  fluency: number
  comprehension: number
}

interface ErrorItem {
  type: string
  original: string
  correction: string
  note: string
}

interface NewWordItem {
  word: string
  translation: string
}

interface EvaluationResult {
  radar: RadarScores
  errors: ErrorItem[]
  new_words: NewWordItem[]
  comment: string
}

interface StatsSummary {
  total_sessions: number
  total_minutes: number
  avg_radar: RadarScores | null
}
```

---

## Шаг 6 — Фронтенд: HistoryPage и статистика

### 6.1 pages/HistoryPage.tsx
- `GET /api/sessions` → список
- Каждая запись: дата, режим, тема, характер, длительность,
  радар-мини (цветные бары или мини-радар)
- Клик → `GET /api/sessions/{id}` → переход на ResultPage (или
  SessionDetail с диалогом + оценкой)

### 6.2 HomePage — статистика
- `GET /api/stats/summary` → кол-во сессий, общее время, средний
  радар
- `StatsCard` компонент — простые цифры
- Ссылка «История» → `/history`

### 6.3 App.tsx — новые маршруты
```tsx
<Route path="/history" element={<HistoryPage />} />
<Route path="/session/:sessionId/result" element={<ResultPage />} />
```

---

## Шаг 7 — Тесты

Все новые тесты используют **реальный LLM** через TestClient и **реальную SQLite** БД.
Мок LLM — только для unit-тестов evaluator (проверка парсинга/ретрая/дедупликации).

### 7.1 test_evaluator.py (unit, мок LLM) — 8 тестов

| Тест | Что проверяет |
|------|---------------|
| `test_evaluator_parses_valid_json` | LLM возвращает валидный JSON с радаром, 2 ошибками, 3 словами → EvaluationResult с правильными полями |
| `test_evaluator_retries_on_invalid_json` | 1-й вызов: `"not json"` (невалидный), 2-й: валидный JSON → EvaluationResult, `llm.calls` == 2 |
| `test_evaluator_fails_after_max_retries` | Оба вызова: мусор → raises `LLMError` или `ValidationError` |
| `test_evaluator_empty_dialog` | Нет user-сообщений (только system+assistant) → EvaluationResult с радар 0, пустые ошибки/слова, комментарий "Недостаточно сообщений" |
| `test_evaluator_deduplicates_errors` | LLM возвращает 2 одинаковые ошибки (same original+correction) → в EvaluationResult только 1 |
| `test_evaluator_radar_scores_in_range` | Все scores 0-100, не отрицательные, не > 100 |
| `test_evaluator_filters_system_messages` | System-сообщения не попадают в промпт LLM (проверка `llm.calls[0]` — нет system в user-content) |
| `test_evaluator_comment_is_russian` | Комментарий содержит кириллицу (LLM должен отвечать на русском) |

### 7.2 test_api.py (end-to-end, реальный LLM + БД) — 10 новых тестов

**POST /api/dialog/end:**

| Тест | Что проверяет |
|------|---------------|
| `test_api_dialog_end_returns_evaluation` | После end: response 200, есть `radar` (4 scores 0-100), `errors` (list), `new_words` (list), `comment` (non-empty string) |
| `test_api_dialog_end_persists_radar_to_db` | После end: `Session.radar_json` не None, `Session.comment` не None, `Session.ended_at` не None |
| `test_api_dialog_end_persists_errors_to_db` | После end: в таблице `Error` есть записи с `session_id`, поля `type`, `original`, `correction`, `note` заполнены |
| `test_api_dialog_end_persists_new_words_to_db` | После end: в таблице `NewWord` есть записи с `session_id`, `word` и `translation` заполнены |
| `test_api_dialog_end_unknown_session_404` | `POST /dialog/end {session_id: "nonexistent"}` → 404 |
| `test_api_dialog_end_already_ended` | Двойной вызов end на одну сессию: второй раз — 409 или 200 с тем же результатом (без повторной оценки) |
| `test_api_dialog_end_after_real_conversation` | Start → 3 message exchanges с реальными ошибками ("I has a sister", "She live in Moscow") → end → errors содержат грамматические ошибки, радар < 100 |

**GET /api/sessions и /api/sessions/{id} с оценкой:**

| Тест | Что проверяет |
|------|---------------|
| `test_api_sessions_list_includes_radar` | После end: `GET /sessions` возвращает `radar_json`, `comment`, `ended_at` в каждой записи |
| `test_api_session_detail_includes_errors_words` | После end: `GET /sessions/{id}` возвращает `errors` (list ErrorItem), `new_words` (list NewWordItem), `radar` |

**GET /api/stats/summary:**

| Тест | Что проверяет |
|------|---------------|
| `test_api_stats_summary_after_sessions` | После 2+ завершённых сессий: `total_sessions` >= 2, `total_minutes` > 0, `avg_radar` не None и имеет 4 scores 0-100 |
| `test_api_stats_summary_empty` | Без сессий: `total_sessions` = 0, `total_minutes` = 0, `avg_radar` = null |
| `test_api_stats_summary_only_unended_sessions` | Сессии есть, но не завершены (без radar_json): `total_sessions` считает все, `avg_radar` = null |

### 7.3 test_db.py (unit, реальная БД) — 4 теста

| Тест | Что проверяет |
|------|---------------|
| `test_db_creates_all_tables` | После `init_db()`: существуют таблицы session, message, error, new_word |
| `test_db_error_foreign_key` | INSERT Error с несуществующим session_id → ForeignKeyError (целостность) |
| `test_db_new_word_foreign_key` | INSERT NewWord с несуществующим session_id → ForeignKeyError |
| `test_db_session_radar_json_nullable` | Session без radar_json сохраняется (NULL), с radar_json — тоже |

### 7.4 test_prompts.py — 2 новых теста

| Тест | Что проверяет |
|------|---------------|
| `test_evaluator_prompt_has_json_instruction` | В промпте есть "Return ONLY valid JSON" и описание структуры (radar, errors, new_words, comment) |
| `test_evaluator_prompt_specifies_russian_notes` | В промпте указано что note и comment — на русском |

### 7.5 Frontend проверки

- `npx tsc --noEmit` — без ошибок (типы EvaluationResult, ErrorItem, NewWordItem, StatsSummary)
- Ручная проверка: ResultPage рендерит радар, ошибки, слова, комментарий
- Ручная проверка: HistoryPage показывает список с радар-мини
- Ручная проверка: HomePage показывает статистику

### 7.6 smoke_test.py — обновление

Добавить шаги в smoke test:

```
1. GET /api/health → 200
2. POST /api/dialog/start {topic_id: "ft_family"} → session_id, starter
3. POST /api/dialog/message {text: "I have a sister"} → reply
4. POST /api/dialog/message {text: "She live in Moscow"} → reply (с ошибкой)
5. POST /api/dialog/end {session_id} → EvaluationResult
   - assert radar has 4 scores 0-100
   - assert errors is a list (may be empty if LLM didn't find)
   - assert new_words is a list
   - assert comment is non-empty
6. GET /api/sessions/{id} → includes errors, new_words, radar
7. GET /api/stats/summary → total_sessions >= 1
```

### Итого тестов: 27 новых

| Файл | Тестов | Тип |
|------|--------|-----|
| test_evaluator.py | 8 | unit (мок LLM) |
| test_api.py | +13 | end-to-end (реальный LLM + БД) |
| test_db.py | 4 | unit (реальная БД) |
| test_prompts.py | +2 | unit |
| smoke_test.py | +3 шага | smoke |
| **Итого новых** | **27** | |

---

## Шаг 8 — Миграция

### 8.1 Что меняется
- `db/models.py` — +Error, +NewWord, +radar_json/comment/ended_at в
  Session
- `dialog/manager.py` — +end_session()
- `routers/dialog.py` — +POST /dialog/end
- `routers/sessions.py` — расширить ответы
- `routers/stats.py` — новый
- `schemas.py` — +EvaluationResult и связанные
- Frontend — +ResultPage, +HistoryPage, +RadarChart, +ErrorTable,
  +NewWordsList, +StatsCard
- `package.json` — +recharts

### 8.2 Удаление старой БД
- При изменении схемы Session — старая БД несовместима
- `rm backend/data/tutor.db` при первом запуске после обновления
- Указать в README

---

## Критерии готовности

- [ ] `POST /api/dialog/end` возвращает радар, ошибки, слова,
      комментарий
- [ ] ResultPage показывает радар (RadarChart), ошибки (таблица),
      слова (список), комментарий
- [ ] Кнопка «Завершить» → оценка → ResultPage
- [ ] Ошибки дедуплицированы (same original+correction = одна)
- [ ] `GET /api/sessions` — список с радаром
- [ ] `GET /api/sessions/{id}` — включает ошибки и слова
- [ ] HistoryPage — список прошлых сессий с датой, темой, радар-мини
- [ ] HomePage — статистика (кол-во сессий, время, средний радар)
- [ ] `GET /api/stats/summary` — корректные цифры
- [ ] Перезагрузка ResultPage — загружает из БД
- [ ] **27 новых тестов зелёные** (8 evaluator unit + 13 API e2e +
      4 DB + 2 prompts)
- [ ] Smoke-тест: start → message → end → проверка структуры оценки
- [ ] TypeScript чистый (`tsc --noEmit`)

---

## Оценка трудозатрат

| Шаг | Объём |
|-----|-------|
| 1. Расширение БД | 0.25 дня |
| 2. Evaluator + промпт | 1 день |
| 3. POST /dialog/end + persist | 0.5 дня |
| 4. API: sessions + stats | 0.5 дня |
| 5. ResultPage + RadarChart + ErrorTable | 1 день |
| 6. HistoryPage + StatsCard | 0.5 дня |
| 7. Тесты (27 новых) | 1 день |
| 8. Миграция | 0.25 дня |
| **Итого** | **~5-6 дней** |

---

## Риски

| Риск | Митигация |
|------|-----------|
| LLM возвращает невалидный JSON | Ретрай с temperature=0.3, если плохой — fallback с упрощённым промптом |
| LLM не находит ошибок в коротком диалоге | Если ошибок 0 — показывать "No errors found!" |
| Радар 0 для сессии < 3 сообщений | Минимум 3 user-сообщения для оценки, иначе — "too short" |
| recharts не работает с тёмной темой | Стилизация через CSS, минимальный размер |
| Схема БД изменилась — старые данные | Удалить tutor.db при разработке, в README — инструкция |