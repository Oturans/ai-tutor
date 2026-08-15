# Stage 4 — Detailed implementation plan
# Assessment (radar), errors, new words, history, statistics

## Fixed decisions

| Parameter | Decision |
|-----------|----------|
| LLM for assessment | deepseek-v4-flash:0731-cloud (same model, if JSON is bad — try glm) |
| JSON format | LLM returns clean JSON, pydantic validation, retry on invalid |
| Completion | "End" button → POST /api/dialog/end → assessment (synchronous) → ResultPage |
| Radar chart | recharts RadarChart on 4 axes |
| History | Separate /history page |
| Statistics | Simple numbers on the home page (session count, total time, average radar) |
| Error duplicates | Deduplication (same original+correction = one record) |
| New words | LLM determines from the learner's replies |

---

## Project structure (new/changed files)

```
backend/
  app/
    db/
      models.py             # CHANGED — +Error, +NewWord, +radar_json in Session
      database.py           # unchanged
    evaluator/
      __init__.py           # NEW
      evaluator.py          # NEW — LLM dialogue assessment
      prompts.py            # NEW — evaluator prompt
    dialog/
      manager.py            # CHANGED — end_session(), duration update
    routers/
      dialog.py             # CHANGED — POST /api/dialog/end
      sessions.py           # CHANGED — errors/words/radar in the response
      stats.py              # NEW — GET /api/stats/summary
    schemas.py              # CHANGED — +EvaluationResult, +EndSessionResponse
    main.py                 # CHANGED — +stats router
  tests/
    test_evaluator.py       # NEW
    test_api.py             # CHANGED — +end, +stats tests

frontend/
  src/
    pages/
      ResultPage.tsx        # NEW — radar + errors + words + comment
      HistoryPage.tsx       # NEW — session list
    components/
      RadarChart.tsx        # NEW — recharts RadarChart wrapper
      ErrorTable.tsx        # NEW — error table
      NewWordsList.tsx      # NEW — new words list
      StatsCard.tsx         # NEW — statistics card
    App.tsx                 # CHANGED — +/history, +/session/:id/result routes
    api/client.ts           # CHANGED — +endSession, +getStats
    types.ts                # CHANGED — +EvaluationResult, +Stats
  package.json             # CHANGED — +recharts
```

---

## Step 1 — Extending the DB

### 1.1 db/models.py — new tables
```python
class Session(SQLModel, table=True):
    # ... existing fields ...
    radar_json: str | None = None        # JSON: {vocabulary, grammar, fluency, comprehension}
    comment: str | None = None           # teacher comment in Russian
    ended_at: datetime | None = None     # when completed

class Error(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="session.id")
    type: str          # grammar | vocabulary | pronunciation | word_order
    original: str      # what the learner said
    correction: str     # the correct version
    note: str          # explanation in Russian

class NewWord(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    session_id: str = Field(foreign_key="session.id")
    word: str
    translation: str   # in Russian
```

### 1.2 Migration
- On `init_db()` SQLModel creates new tables automatically
- Existing DB: new columns in `session` — SQLite adds them if `create_all`
  (may require deleting the old DB during development)
- During development — just delete `data/tutor.db` on schema change

### 1.3 Check
- `init_db()` creates 4 tables: session, message, error, new_word

---

## Step 2 — Evaluator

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
        # Filter only user + assistant (without system)
        dialog = [m for m in messages if m["role"] != "system"]
        user_messages = [m for m in dialog if m["role"] == "user"]
        if not user_messages:
            return EvaluationResult(
                radar=RadarScores(vocabulary=0, grammar=0, fluency=0, comprehension=0),
                errors=[], new_words=[],
                comment="Not enough messages to assess."
            )

        prompt = EVALUATOR_SYSTEM_PROMPT + "\n\nConversation:\n"
        for m in dialog:
            role = "Learner" if m["role"] == "user" else "Teacher"
            prompt += f"{role}: {m['content']}\n"
        prompt += "\nReturn JSON now."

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

### 2.3 Error deduplication
- After getting `errors` from the LLM — deduplicate:
  ```python
  seen = set()
  unique = []
  for e in errors:
      key = (e.original, e.correction)
      if key not in seen:
          seen.add(key)
          unique.append(e)
  ```

### 2.4 Tests
- `test_evaluator_parses_valid_json` — mock LLM returns valid JSON →
  EvaluationResult
- `test_evaluator_retries_on_invalid_json` — first call: garbage, second:
  valid JSON → EvaluationResult
- `test_evaluator_empty_dialog` — no user messages → empty assessment
- `test_evaluator_deduplicates_errors` — two identical → one

---

## Step 3 — Session completion (POST /api/dialog/end)

### 3.1 dialog/manager.py — end_session
```python
async def end_session(self, session_id: str, evaluator: Evaluator) -> EvaluationResult:
    lock = self._ensure_session(session_id)
    async with lock:
        history = self._sessions[session_id]
        result = await evaluator.evaluate(history)
        # Save to DB
        self._save_evaluation_to_db(session_id, result)
        # Update duration
        self._update_session_duration(session_id)
        return result
```

### 3.2 routers/dialog.py — POST /api/dialog/end
```
Request: {session_id: str}
Response: EvaluationResult (radar + errors + new_words + comment)
```
- Find the session (404 if absent)
- Call the evaluator
- Save radar, errors, words to the DB
- Return EvaluationResult

### 3.3 Saving to the DB
- `Session.radar_json` = radar JSON
- `Session.comment` = comment
- `Session.ended_at` = now
- `Session.duration_sec` = ended_at - created_at
- `Error` — one record per unique error
- `NewWord` — one record per word

### 3.4 Tests
- `test_api_dialog_end_returns_evaluation` — after end: radar, errors, words,
  comment
- `test_api_dialog_end_persists_to_db` — the DB has errors, words, radar
- `test_api_dialog_end_unknown_session_404`

---

## Step 4 — API: sessions with assessment and statistics

### 4.1 routers/sessions.py — extend
- `GET /api/sessions` — add `radar_json`, `comment`, `ended_at`
- `GET /api/sessions/{id}` — add `errors`, `new_words`, `radar`

### 4.2 routers/stats.py — new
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
- Computed from the DB: count sessions, sum duration_sec, avg radar_json

### 4.3 Tests
- `test_api_stats_summary` — after several sessions — correct numbers
- `test_api_session_detail_includes_errors_words` — errors and words in the
  response

---

## Step 5 — Frontend: ResultPage

### 5.1 Install recharts
- `npm install recharts`

### 5.2 components/RadarChart.tsx
- Props: `radar: RadarScores`
- recharts RadarChart with 4 axes: vocabulary, grammar, fluency,
  comprehension
- Minimal styling for the dark theme

### 5.3 components/ErrorTable.tsx
- Props: `errors: ErrorItem[]`
- Table: type (badge) | was | became | explanation
- If no errors — "No errors found! Great job!"

### 5.4 components/NewWordsList.tsx
- Props: `words: NewWordItem[]`
- List: word — translation
- If empty — "No new words this session."

### 5.5 pages/ResultPage.tsx
- Gets `EvaluationResult` via location state (from SessionPage) or loads via
  `GET /api/sessions/{id}` on reload
- Layout:
  - Radar on top
  - Teacher comment
  - Errors (ErrorTable)
  - New words (NewWordsList)
  - Buttons: "Repeat" (to home), "View dialogue" (to SessionDetail)

### 5.6 SessionPage — update handleEnd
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

### 5.7 types.ts — new types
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

## Step 6 — Frontend: HistoryPage and statistics

### 6.1 pages/HistoryPage.tsx
- `GET /api/sessions` → list
- Each record: date, mode, topic, character, duration, mini-radar (colored
  bars or mini-radar)
- Click → `GET /api/sessions/{id}` → navigate to ResultPage (or SessionDetail
  with dialogue + assessment)

### 6.2 HomePage — statistics
- `GET /api/stats/summary` → session count, total time, average radar
- `StatsCard` component — simple numbers
- "History" link → `/history`

### 6.3 App.tsx — new routes
```tsx
<Route path="/history" element={<HistoryPage />} />
<Route path="/session/:sessionId/result" element={<ResultPage />} />
```

---

## Step 7 — Tests

All new tests use the **real LLM** via TestClient and a **real SQLite** DB.
Mock LLM — only for evaluator unit tests (checking parsing/retry/dedup).

### 7.1 test_evaluator.py (unit, mock LLM) — 8 tests

| Test | What it checks |
|------|---------------|
| `test_evaluator_parses_valid_json` | LLM returns valid JSON with radar, 2 errors, 3 words → EvaluationResult with correct fields |
| `test_evaluator_retries_on_invalid_json` | 1st call: `"not json"` (invalid), 2nd: valid JSON → EvaluationResult, `llm.calls` == 2 |
| `test_evaluator_fails_after_max_retries` | Both calls: garbage → raises `LLMError` or `ValidationError` |
| `test_evaluator_empty_dialog` | No user messages (only system+assistant) → EvaluationResult with radar 0, empty errors/words, comment "Not enough messages" |
| `test_evaluator_deduplicates_errors` | LLM returns 2 identical errors (same original+correction) → only 1 in EvaluationResult |
| `test_evaluator_radar_scores_in_range` | All scores 0-100, not negative, not > 100 |
| `test_evaluator_filters_system_messages` | System messages do not reach the LLM prompt (check `llm.calls[0]` — no system in user-content) |
| `test_evaluator_comment_is_russian` | The comment contains Cyrillic (LLM must reply in Russian) |

### 7.2 test_api.py (end-to-end, real LLM + DB) — 10 new tests

**POST /api/dialog/end:**

| Test | What it checks |
|------|---------------|
| `test_api_dialog_end_returns_evaluation` | After end: response 200, has `radar` (4 scores 0-100), `errors` (list), `new_words` (list), `comment` (non-empty string) |
| `test_api_dialog_end_persists_radar_to_db` | After end: `Session.radar_json` not None, `Session.comment` not None, `Session.ended_at` not None |
| `test_api_dialog_end_persists_errors_to_db` | After end: the `Error` table has records with `session_id`, fields `type`, `original`, `correction`, `note` filled |
| `test_api_dialog_end_persists_new_words_to_db` | After end: the `NewWord` table has records with `session_id`, `word` and `translation` filled |
| `test_api_dialog_end_unknown_session_404` | `POST /dialog/end {session_id: "nonexistent"}` → 404 |
| `test_api_dialog_end_already_ended` | Double end call on one session: second time — 409 or 200 with the same result (no re-assessment) |
| `test_api_dialog_end_after_real_conversation` | Start → 3 message exchanges with real errors ("I has a sister", "She live in Moscow") → end → errors contain grammar errors, radar < 100 |

**GET /api/sessions and /api/sessions/{id} with assessment:**

| Test | What it checks |
|------|---------------|
| `test_api_sessions_list_includes_radar` | After end: `GET /sessions` returns `radar_json`, `comment`, `ended_at` in each record |
| `test_api_session_detail_includes_errors_words` | After end: `GET /sessions/{id}` returns `errors` (list ErrorItem), `new_words` (list NewWordItem), `radar` |

**GET /api/stats/summary:**

| Test | What it checks |
|------|---------------|
| `test_api_stats_summary_after_sessions` | After 2+ completed sessions: `total_sessions` >= 2, `total_minutes` > 0, `avg_radar` not None and has 4 scores 0-100 |
| `test_api_stats_summary_empty` | Without sessions: `total_sessions` = 0, `total_minutes` = 0, `avg_radar` = null |
| `test_api_stats_summary_only_unended_sessions` | Sessions exist but not completed (no radar_json): `total_sessions` counts all, `avg_radar` = null |

### 7.3 test_db.py (unit, real DB) — 4 tests

| Test | What it checks |
|------|---------------|
| `test_db_creates_all_tables` | After `init_db()`: tables session, message, error, new_word exist |
| `test_db_error_foreign_key` | INSERT Error with a nonexistent session_id → ForeignKeyError (integrity) |
| `test_db_new_word_foreign_key` | INSERT NewWord with a nonexistent session_id → ForeignKeyError |
| `test_db_session_radar_json_nullable` | Session without radar_json saves (NULL), with radar_json — also |

### 7.4 test_prompts.py — 2 new tests

| Test | What it checks |
|------|---------------|
| `test_evaluator_prompt_has_json_instruction` | The prompt has "Return ONLY valid JSON" and a structure description (radar, errors, new_words, comment) |
| `test_evaluator_prompt_specifies_russian_notes` | The prompt specifies that note and comment are in Russian |

### 7.5 Frontend checks

- `npx tsc --noEmit` — no errors (types EvaluationResult, ErrorItem,
  NewWordItem, StatsSummary)
- Manual check: ResultPage renders radar, errors, words, comment
- Manual check: HistoryPage shows a list with mini-radar
- Manual check: HomePage shows statistics

### 7.6 smoke_test.py — update

Add steps to the smoke test:

```
1. GET /api/health → 200
2. POST /api/dialog/start {topic_id: "ft_family"} → session_id, starter
3. POST /api/dialog/message {text: "I have a sister"} → reply
4. POST /api/dialog/message {text: "She live in Moscow"} → reply (with error)
5. POST /api/dialog/end {session_id} → EvaluationResult
   - assert radar has 4 scores 0-100
   - assert errors is a list (may be empty if LLM didn't find)
   - assert new_words is a list
   - assert comment is non-empty
6. GET /api/sessions/{id} → includes errors, new_words, radar
7. GET /api/stats/summary → total_sessions >= 1
```

### Total tests: 27 new

| File | Tests | Type |
|------|-------|------|
| test_evaluator.py | 8 | unit (mock LLM) |
| test_api.py | +13 | end-to-end (real LLM + DB) |
| test_db.py | 4 | unit (real DB) |
| test_prompts.py | +2 | unit |
| smoke_test.py | +3 steps | smoke |
| **Total new** | **27** | |

---

## Step 8 — Migration

### 8.1 What changes
- `db/models.py` — +Error, +NewWord, +radar_json/comment/ended_at in Session
- `dialog/manager.py` — +end_session()
- `routers/dialog.py` — +POST /dialog/end
- `routers/sessions.py` — extend responses
- `routers/stats.py` — new
- `schemas.py` — +EvaluationResult and related
- Frontend — +ResultPage, +HistoryPage, +RadarChart, +ErrorTable,
  +NewWordsList, +StatsCard
- `package.json` — +recharts

### 8.2 Deleting the old DB
- On Session schema change — the old DB is incompatible
- `rm backend/data/tutor.db` on first run after the update
- Note in README

---

## Readiness criteria

- [ ] `POST /api/dialog/end` returns radar, errors, words, comment
- [ ] ResultPage shows radar (RadarChart), errors (table), words (list),
      comment
- [ ] "End" button → assessment → ResultPage
- [ ] Errors deduplicated (same original+correction = one)
- [ ] `GET /api/sessions` — list with radar
- [ ] `GET /api/sessions/{id}` — includes errors and words
- [ ] HistoryPage — list of past sessions with date, topic, mini-radar
- [ ] HomePage — statistics (session count, time, average radar)
- [ ] `GET /api/stats/summary` — correct numbers
- [ ] ResultPage reload — loads from the DB
- [ ] **27 new tests green** (8 evaluator unit + 13 API e2e + 4 DB + 2
      prompts)
- [ ] Smoke test: start → message → end → check assessment structure
- [ ] TypeScript clean (`tsc --noEmit`)

---

## Effort estimate

| Step | Volume |
|------|--------|
| 1. Extend DB | 0.25 day |
| 2. Evaluator + prompt | 1 day |
| 3. POST /dialog/end + persist | 0.5 day |
| 4. API: sessions + stats | 0.5 day |
| 5. ResultPage + RadarChart + ErrorTable | 1 day |
| 6. HistoryPage + StatsCard | 0.5 day |
| 7. Tests (27 new) | 1 day |
| 8. Migration | 0.25 day |
| **Total** | **~5-6 days** |

---

## Risks

| Risk | Mitigation |
|------|-----------|
| LLM returns invalid JSON | Retry with temperature=0.3, if bad — fallback with a simplified prompt |
| LLM finds no errors in a short dialogue | If 0 errors — show "No errors found!" |
| Radar 0 for a session < 3 messages | Minimum 3 user messages for assessment, otherwise — "too short" |
| recharts doesn't work with the dark theme | Styling via CSS, minimal size |
| DB schema changed — old data | Delete tutor.db during development, README — instructions |
