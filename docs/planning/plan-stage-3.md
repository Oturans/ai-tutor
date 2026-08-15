# Stage 3 — Detailed implementation plan
# Topic catalog, characters, all modes, SQLite

## Fixed decisions

| Parameter | Decision |
|-----------|----------|
| Navigation | React Router (react-router-dom) |
| Session start | `POST /api/dialog/start {topic_id}` → `{session_id, starter}` |
| Starter reply | LLM generates (call with an empty user message) |
| Completion | "End" button → return to home, no assessment |
| Topic catalog | Python dataclass in `app/catalog/topics.py` |
| Mode filter | Tabs on top (All / Free talk / Role-play / Description / Grammar) |
| Storage | SQLite: sessions + messages tables (assessment/errors — stage 4) |
| Timer | Frontend timer, at ~4 min — LLM inject with wrap_up flag |
| Session persist | SQLite, continue on reload |

---

## Project structure (new/changed files)

```
backend/
  app/
    catalog/
      __init__.py
      topics.py             # NEW — topic catalog (dataclass)
    db/
      __init__.py
      database.py           # NEW — SQLite init, session
      models.py             # NEW — Session, Message models
    dialog/
      manager.py            # CHANGED — start_session(topic_id), SQLite persist
    llm/
      prompts.py            # CHANGED — 3 characters, parameterized prompts
    routers/
      catalog.py            # NEW — GET /api/catalog
      dialog.py             # CHANGED — POST /api/dialog/start, about persist
      sessions.py           # NEW — GET /api/sessions, GET /api/sessions/{id}
    schemas.py              # CHANGED — new schemas
    main.py                 # CHANGED — init DB, new routers
  pyproject.toml            # CHANGED — +sqlmodel, +aiosqlite
  tests/
    test_catalog.py         # NEW
    test_dialog_start.py    # NEW

frontend/
  src/
    pages/
      HomePage.tsx          # NEW — topic catalog, filter, selection
      SessionPage.tsx       # NEW — chat + push-to-talk + timer + end
    components/
      TopicCard.tsx         # NEW — topic card
      ModeTabs.tsx          # NEW — mode filter tabs
      SessionTimer.tsx      # NEW — time countdown
    api/
      client.ts             # CHANGED — +startSession, +getCatalog, +getSessions
    App.tsx                 # CHANGED — Router with two routes
    types.ts                # CHANGED — +Topic, +SessionInfo
  package.json             # CHANGED — +react-router-dom
```

---

## Step 1 — Dependencies and SQLite

### 1.1 Backend dependencies
- `uv add sqlmodel aiosqlite`
- SQLite file: `backend/data/tutor.db` (created automatically, `.gitignore` +
  `data/`)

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
    duration_sec: int = 0                       # updated on completion

class Message(SQLModel, table=True):
    id: int = Field(primary_key=True, autoincrement=True)
    session_id: str = Field(foreign_key="session.id")
    role: str                                   # system | user | assistant
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
```

### 1.3 db/database.py
- `async def init_db()` — creates tables at startup
- `async def get_session() -> AsyncSession` — session factory
- Uses `aiosqlite` via `sqlmodel` async

### 1.4 main.py — init DB in lifespan
```python
async def lifespan(app):
    await init_db()
    # ... rest
```

### 1.5 Check
- `python -c "from app.db.database import init_db; asyncio.run(init_db())"` —
  creates `data/tutor.db`

---

## Step 2 — Topic catalog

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

# Initial set (24 topics)
TOPICS: list[Topic] = [
    # Free talk (Emma) — 6
    Topic("ft_family", "free_talk", "My family", "My family", "Talk about your family", "emma"),
    Topic("ft_job", "free_talk", "My job", "My job", "Tell about your job", "emma"),
    Topic("ft_food", "free_talk", "Food", "Food I like", "Favorite food and restaurants", "emma"),
    Topic("ft_home", "free_talk", "My home", "My home", "Describe your home", "emma"),
    Topic("ft_hobbies", "free_talk", "Hobbies", "My hobbies", "Your interests", "emma"),
    Topic("ft_weather", "free_talk", "Weather", "Weather & seasons", "Talk about the weather", "emma"),
    # Role-play (Tom) — 7
    Topic("rp_cafe", "role_play", "Café", "Café", "Order food in a café", "tom"),
    Topic("rp_airport", "role_play", "Airport", "Airport", "Check in for a flight", "tom"),
    Topic("rp_hotel", "role_play", "Hotel", "Hotel", "Check into a hotel", "tom"),
    Topic("rp_shop", "role_play", "Shop", "Shop", "Buy clothes", "tom"),
    Topic("rp_doctor", "role_play", "Doctor", "Doctor", "See a doctor", "tom"),
    Topic("rp_directions", "role_play", "Directions", "Directions", "Ask how to get somewhere", "tom"),
    Topic("rp_bank", "role_play", "Bank", "Bank", "Open an account", "tom"),
    # Description (Emma) — 5
    Topic("desc_day", "description", "My day", "My day", "Tell about your day", "emma"),
    Topic("desc_room", "description", "My room", "My room", "Describe your room", "emma"),
    Topic("desc_weekend", "description", "Weekend", "Last weekend", "What you did on the weekend", "emma"),
    Topic("desc_friend", "description", "Best friend", "My best friend", "Tell about your friend", "emma"),
    Topic("desc_city", "description", "My city", "My city", "Describe your city", "emma"),
    # Grammar (Grace) — 6
    Topic("gr_present", "grammar", "Present Simple", "Present Simple", "Practice Present Simple", "grace", "Present Simple"),
    Topic("gr_past", "grammar", "Past Simple", "Past Simple", "Practice Past Simple", "grace", "Past Simple"),
    Topic("gr_there_is", "grammar", "There is/are", "There is/are", "Practice there is/are", "grace", "there is/are"),
    Topic("gr_can", "grammar", "Can/can't", "Can/can't", "Practice can/can't", "grace", "can/can't"),
    Topic("gr_comparatives", "grammar", "Comparatives", "Comparatives", "Practice comparatives", "grace", "comparatives"),
    Topic("gr_going_to", "grammar", "Going to / will", "Going to / will", "Practice going to / will", "grace", "going to / will"),
]
```

### 2.2 routers/catalog.py
- `GET /api/catalog` → `{"topics": [Topic...]}` (all topics)
- `GET /api/catalog?mode=role_play` → filter by mode (optional, the frontend
  can filter itself)

### 2.3 Test test_catalog.py
- All 24 topics present
- Each mode has the expected number of topics
- Each character matches the mode (emma → free_talk/description, tom →
  role_play, grace → grammar)

---

## Step 3 — Characters and prompts

### 3.1 llm/prompts.py — 3 characters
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

### 3.2 Check
- Unit test: `build_system_prompt("emma", "free_talk", "My family")` contains
  "Emma", "A1-A2", "My family"
- `build_system_prompt("grace", "grammar", "Past Simple", "Past Simple")`
  contains "Past Simple", "Grace"

---

## Step 4 — Dialog Manager + SQLite persist

### 4.1 dialog/manager.py — changes
- `start_session(session_id, topic_id)` — finds the Topic in the catalog,
  builds the prompt via `build_system_prompt`, saves the Session to SQLite
- `respond_text(session_id, user_text)` — saves each message to SQLite (user +
  assistant)
- `_ensure_session` — if the session is not in-memory, tries to load from
  SQLite (for page reload)
- `inject_wrap_up(session_id)` — adds a system message to history "The session
  is ending soon. Wrap up naturally." (for the timer)

### 4.2 Saving to SQLite
- On `start_session` — INSERT into `sessions`
- On each `respond_text` — INSERT user message, then INSERT assistant message
- In-memory history remains for LLM context, SQLite — for persist

### 4.3 Loading from SQLite
- `_ensure_session(session_id)`:
  1. Check in-memory — if present, return
  2. Load from SQLite — if present, restore in-memory history
  3. If nowhere — error (session_id must be created via /dialog/start)

### 4.4 Tests
- `test_start_session_creates_db_record` — after start_session there is a
  record in the DB
- `test_respond_text_persists_messages` — after respond_text there are 2+
  messages in the DB
- `test_load_session_from_db` — after in-memory restart, the session is
  restored

---

## Step 5 — API endpoints

### 5.1 POST /api/dialog/start
```
Request: {topic_id: str}
Response: {session_id: str, starter: str, topic: Topic}
```
- Find the Topic in the catalog (404 if absent)
- Generate session_id (uuid4)
- `dialog.start_session(session_id, topic_id)` — builds the prompt, saves to
  DB
- Call LLM with the system prompt + empty user message (or "Hello") → starter
- Save the starter as an assistant message in the DB
- Return session_id + starter + topic

### 5.2 POST /api/dialog/message (existing, update)
- Add a check that the session exists (if not — 404, not auto-creation)
- Save messages to SQLite

### 5.3 POST /api/dialog/voice (existing, update)
- Same session check
- Save messages to SQLite

### 5.4 GET /api/sessions
- List of the last 50 sessions (id, topic_id, mode, character, created_at,
  duration_sec)
- From SQLite

### 5.5 GET /api/sessions/{id}
- Session + all messages
- From SQLite

### 5.6 GET /api/catalog (from step 2.2)

### 5.7 Schemas (schemas.py)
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

## Step 6 — Frontend: React Router and screens

### 6.1 Install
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
- `GET /api/catalog` → list of topics
- `ModeTabs` — filter: All / Free talk / Role-play / Description / Grammar
- `TopicCard` — card: title_ru, description_ru, character badge
- Click → `POST /api/dialog/start {topic_id}` → `navigate(/session/${session_id})`
  + pass starter via state

### 6.4 pages/SessionPage.tsx
- Parameter: `sessionId` from URL
- Load the starter (from state or `GET /api/sessions/{id}`)
- Chat (as now, move to SessionPage)
- Push-to-talk + ModeToggle (as now)
- `SessionTimer` — counts from 0, at ~4 min — `POST /api/dialog/message` with
  the wrap_up flag (or a special endpoint)
- "End" button → `navigate("/")`
- On reload — `GET /api/sessions/{id}` → restore the chat

### 6.5 components/TopicCard.tsx
- Props: topic, onClick
- Styles: card with mode, character, description

### 6.6 components/ModeTabs.tsx
- Props: activeMode, onChange
- Tabs: All / Free talk / Role-play / Description / Grammar

### 6.7 components/SessionTimer.tsx
- Props: sessionId, onWrapUp
- Counts from 0, at 4 min — triggers onWrapUp (sends a wrap_up request)
- Display: "0:00" → "4:00"

### 6.8 api/client.ts — new methods
- `getCatalog()` → GET /api/catalog
- `startSession(topicId)` → POST /api/dialog/start
- `getSessions()` → GET /api/sessions
- `getSessionDetail(id)` → GET /api/sessions/{id}

### 6.9 types.ts — new types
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

## Step 7 — Timer and wrap-up

### 7.1 SessionTimer.tsx
- `useEffect` with `setInterval` — count every second
- At `elapsed >= 240` (4 min) — call `onWrapUp()`
- `onWrapUp` → `POST /api/dialog/message` with `wrap_up: true` (or a separate
  `POST /api/dialog/wrap-up`)

### 7.2 Backend wrap-up
- `POST /api/dialog/wrap-up {session_id}` — adds a system message to history:
  "The session is ending soon. Wrap up the conversation naturally. Say
  goodbye."
- Calls LLM → returns a farewell reply
- The frontend shows it in chat

---

## Step 8 — Tests

### 8.1 Backend unit tests
- `test_catalog.py` — 24 topics, structure, character↔mode match
- `test_dialog_start.py` — session start, DB check, starter not empty
- `test_prompts.py` — build_system_prompt for each character and mode
- Existing tests — update (DialogManager API changed)

### 8.2 Smoke check
- `make smoke` — update: start a session via API, choose a topic, check the
  dialogue
- Full path: catalog → start → message → voice → wrap-up → end

---

## Step 9 — Migrating existing code

### 9.1 What changes in existing files
- `dialog/manager.py` — `start_session` takes `topic_id` instead of a `topic`
  string, saves to SQLite
- `routers/dialog.py` — `POST /dialog/message` and `/dialog/voice` check
  session existence (404 if absent)
- `App.tsx` — split into HomePage + SessionPage, add Router
- `api/client.ts` — new methods, sendText/sendVoice check session_id
- `types.ts` — new types
- `prompts.py` — `emma_system_prompt` replaced by `build_system_prompt`

### 9.2 What is removed
- `STARTER_REPLY` in prompts.py (LLM generates)
- Hardcoded topic "My family" in DialogManager
- session_id from localStorage (now from URL /session/:sessionId)

---

## Readiness criteria

- [ ] `GET /api/catalog` returns 24 topics
- [ ] `POST /api/dialog/start {topic_id}` creates a session in SQLite, returns
      a starter
- [ ] HomePage shows the catalog with a filter by 4 modes
- [ ] Click on a topic → navigate to SessionPage, Emma/Tom/Grace greets with a
      starter
- [ ] Text and voice dialogue work with the selected character
- [ ] Text/voice switching works
- [ ] The timer counts time, at 4 min — a wrap-up reply from the teacher
- [ ] "End" button → return to home
- [ ] Reloading the session page — the dialogue is restored from SQLite
- [ ] `GET /api/sessions` — list of past sessions
- [ ] Unit tests: catalog, prompts, dialog_start — green
- [ ] Smoke test passes

---

## Effort estimate

| Step | Volume |
|------|--------|
| 1. SQLite + models | 0.5 day |
| 2. Topic catalog | 0.5 day |
| 3. Characters and prompts | 0.5 day |
| 4. Dialog Manager + persist | 1 day |
| 5. API endpoints | 0.5 day |
| 6. Frontend: Router + screens | 1–1.5 days |
| 7. Timer and wrap-up | 0.5 day |
| 8. Tests | 0.5 day |
| 9. Migration | 0.5 day |
| **Total** | **~5–6 days** |

---

## Risks

| Risk | Mitigation |
|------|-----------|
| SQLite migrations on schema change | Simple schema, on change — recreate the DB (MVP data not critical) |
| LLM generates the starter slowly (2 sec) | Show "loading" on the card on click |
| Restoring a session from SQLite — desync with in-memory | Load the full history from the DB in _ensure_session |
| React Router SSR/CSR | Only CSR (Vite SPA), no problems |
| Characters not distinguishable by style | Test prompts manually, adjust personality descriptions |
