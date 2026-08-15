# AI English Tutor — implementation plan

## Fixed decisions

| Parameter | Decision |
|-----------|----------|
| Frontend | React + Vite + TypeScript |
| Backend | Python 3.11+ / FastAPI / uvicorn |
| STT | faster-whisper (local) |
| TTS | Silero or Piper (local) — choose at stage 0 |
| LLM | ollama cloud — specific model(s) chosen at stage 0 |
| Storage | SQLite (sqlmodel) |
| Speech input | Push-to-talk |
| Tests | Unit on dialog manager + evaluator, smoke on key flows |
| Order | First a working dialogue (voice+text, one mode), then expand |

---

## Stage 0 — Measurements and component selection

**Goal:** remove uncertainty about models and latency before development
starts. Result — fixed decisions in `docs/decisions.md`.

### 0.1 STT measurement (faster-whisper)
- Install `faster-whisper`, test `tiny` and `base` models on 3–5 short audio
  clips (English, A1 level, 5–15 sec).
- Measure: recognition time, quality (WER by eye), model size.
- Target threshold: recognition of 5-sec audio < 1 sec on the dev machine.
- Record the model in `decisions.md`.

### 0.2 TTS measurement (Silero vs Piper)
- Silero: `pip install silero`, generate an en phrase, measure latency of the
  first and subsequent generations, quality by ear.
- Piper: install, en_US voice, same measurements.
- Criteria: first-generation latency < 2 sec, en-voice quality acceptable for
  A1-A2 (clear, not robotic).
- Record the TTS engine.

### 0.3 LLM measurement (ollama cloud)
- List of available models — obtain from the environment / provider.
- For each candidate model run 2 tests:
  - **Dialogue test**: system prompt (character Emma, A1-A2, topic "My
    family"), user reply "I have sister. She live in Moscow." → assess: does
    it hold the level, echo correction, reply length, speed (TTFB, time to
    completion).
  - **Assessment test**: prompt with a 6-reply history, request radar +
    errors + new words in JSON → assess output structure, JSON stability,
    parsing quality.
- Candidates for assessment: look among the provided ollama cloud models
  (prefer models with good instruction following and system prompt support).
- Decide: one model for everything, or dialogue=fast + assessment=smart.
- Record in `decisions.md`: model name(s), system prompts (drafts), JSON
  format for assessment.

### 0.4 Stage 0 artifacts
- `docs/decisions.md` — all fixed decisions.
- `scripts/bench_stt.py`, `scripts/bench_tts.py`, `scripts/bench_llm.py` —
  measurement scripts (kept in the repo).
- `docs/prompts/` — drafts of system prompts for each character and for the
  evaluator.

### 0.5 Criteria to move to stage 1
- STT model chosen and measured.
- TTS engine chosen and measured.
- LLM model(s) chosen, prompts drafted, assessment JSON schema fixed.

---

## Stage 1 — Project skeleton and working text dialogue

**Goal:** end-to-end text dialogue with one character and one topic, without
voice, without assessment, without DB. Confirm the architecture.

### 1.1 Project structure
```
ai-tutor/
  backend/
    app/
      main.py              # FastAPI app, routers
      config.py            # settings (models, paths, ollama url)
      schemas.py           # Pydantic request/response models
      llm/
        client.py          # ollama cloud client (httpx)
        prompts.py         # character system prompts
      dialog/
        manager.py         # context assembly, LLM call, echo correction
      routers/
        dialog.py          # POST /api/dialog/message
        health.py          # GET /api/health
    tests/
      test_dialog_manager.py
    pyproject.toml         # dependencies (uv or poetry)
  frontend/
    src/
      App.tsx
      main.tsx
      components/
        Chat.tsx           # chat window
        MessageInput.tsx   # text input
      api/
        client.ts          # fetch wrapper
    package.json
    vite.config.ts
  docs/
    spec.md
    plan.md
    decisions.md
    prompts/
```

### 1.2 Backend — task by task
1. `pyproject.toml`: fastapi, uvicorn, httpx, pydantic, python-dotenv.
   Package manager — **uv** (fast, modern).
2. `config.py`: read from `.env` — `OLLAMA_BASE_URL`, `OLLAMA_MODEL`,
   `WHISPER_MODEL`.
3. `llm/client.py`: `async def chat(messages: list[dict]) -> str` — call
   ollama cloud via httpx, error handling, timeout.
4. `llm/prompts.py`: system prompt for Emma (free talk, topic "My family",
   A1-A2, echo correction of critical errors, short replies).
5. `dialog/manager.py`:
   - `class DialogManager` — holds session history in-memory.
   - `async def respond(user_text: str, session_id: str) -> str` — assembles
     messages = [system] + history + [user], calls LLM, adds replies to
     history, returns the answer.
   - in-memory `dict[session_id -> list[dict]]`.
6. `routers/dialog.py`: `POST /api/dialog/message` — `{session_id, text}` →
   `{reply, session_id}`.
7. `routers/health.py`: `GET /api/health` → `{status: "ok"}`.
8. `main.py`: wire routers, CORS for localhost:5173.
9. Unit tests: `test_dialog_manager.py` — mock LLM client, verify context
   assembly and history update. `test_health.py`.

### 1.3 Frontend — task by task
1. `npm create vite@latest frontend -- --template react-ts`.
2. Base components: `App.tsx` (state — message list), `Chat.tsx` (render
   messages), `MessageInput.tsx` (textarea + send button).
3. `api/client.ts`: `sendMessage(text, sessionId)` → POST to
   `http://localhost:8000/api/dialog/message`.
4. Wiring: input → request → reply → add to chat.
5. Simple sessionId (uuid on page load).

### 1.4 Stage 1 readiness criteria
- Run `uvicorn` + `vite dev`, type "I have sister", get an Emma reply in
  A1-A2 style, history stored in the session.
- Dialog manager unit tests green.

---

## Stage 2 — Voice input and output (push-to-talk)

**Goal:** add voice recording → STT → reply → TTS → playback to the text
dialogue.

### 2.1 Backend — STT
1. Dependencies: `faster-whisper`.
2. `app/stt/transcriber.py`:
   - `class WhisperTranscriber` — loads the model at startup (single instance,
     reused).
   - `async def transcribe(audio_bytes: bytes) -> str` — convert webm/opus →
     wav (via `av` or `pydub`), recognize, return text.
3. `routers/stt.py`: `POST /api/stt` — multipart `audio` → `{text}`.

### 2.2 Backend — TTS
1. Dependencies: Silero (`silero`) or Piper (per stage 0 decision).
2. `app/ttssynth/synth.py`:
   - `class TTSSynthesizer` — loads the model/voice at startup.
   - `async def synthesize(text: str) -> bytes` — returns WAV/MP3 bytes.
3. `routers/tts.py`: `POST /api/tts` — `{text}` → audio response
   (StreamingResponse or `audio/wav`).

### 2.3 Backend — combined voice endpoint
- `routers/dialog.py`: `POST /api/dialog/voice` — multipart `audio` +
  `session_id` → STT → dialog manager → TTS → `StreamingResponse(audio)` +
  header `X-Transcript-User` / `X-Transcript-Teacher` (or JSON wrapper).
- Alternative: return JSON `{user_text, reply_text, audio_url}` + separate
  `GET /api/audio/{id}`. Choose the simpler one for the frontend — lean toward
  JSON + audio_url.

### 2.4 Frontend — recording
1. `hooks/useRecorder.ts` — MediaRecorder API:
   - `start()` — `getUserMedia({audio})`, start recording, accumulate chunks.
   - `stop()` — collect Blob (webm/opus), return it.
2. `components/PushToTalkButton.tsx`:
   - press-and-hold (mousedown/touchstart → start, mouseup → stop).
   - visual states: idle / recording / processing.
3. Integration in `App.tsx`:
   - push-to-talk → Blob → POST `/api/dialog/voice` → `user_text` in chat +
     `reply_text` in chat + play `audio_url` via `<audio>`.
4. "voice / text" toggle — determines what to show: push-to-talk button or
   text input. Can show both.

### 2.5 Stage 2 readiness criteria
- Hold the button → say "I have sister" → release → my text (recognized)
  appears in chat + Emma's text reply + the reply is voiced.
- Text input also works.
- STT/TTS unit tests can be skipped (depend on models), but a smoke test:
  `POST /api/dialog/voice` returns 200.

---

## Stage 3 — Topic catalog, characters, and all modes

**Goal:** the user selects a mode and topic from the catalog, gets the right
character and system prompt.

### 3.1 Catalog (data)
- `app/catalog/topics.py` — list of topics, structure:
  ```python
  @dataclass
  class Topic:
      id: str
      mode: Literal["free_talk", "role_play", "description", "grammar"]
      title_ru: str
      title_en: str
      description_ru: str
      starter_en: str        # teacher's first reply
      target_grammar: str | None
      character: str          # "emma" | "tom" | "grace"
  ```
- Fill the initial set from spec.md (section 8).
- `routers/catalog.py`: `GET /api/catalog` → list of topics.

### 3.2 Characters and prompts
- `app/llm/prompts.py` — system prompts for Emma, Tom, Grace. Each prompt is
  parameterized: topic, target grammar (if grammar mode), starter reply.
- Prompt structure (draft):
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
  - role_play: "You are playing the role of {role}. Stay in character. Guide
    the situation to a natural conclusion."
  - grammar: "Focus the conversation on {target_grammar}. Ask questions that
    prompt the learner to use this structure. Praise correct usage
    naturally."
  - description: "Ask follow-up questions to help the learner expand: who,
    what, where, when, why."

### 3.3 Dialog manager — support for topic sessions
- `DialogManager` is extended: a session stores not only history but also
  `topic_id`, `character`, `mode`.
- `start_session(topic_id) -> session_id` — assembles the system prompt, adds
  the starter as the first assistant message.
- `respond(session_id, user_text)` — uses the session context.

### 3.4 Frontend — selection screen
1. `pages/HomePage.tsx` — grid of topic cards from `GET /api/catalog`, filter
   by mode (tabs: Free talk / Role-play / Description / Grammar).
2. Click on a card → `POST /api/dialog/start {topic_id}` → `session_id` +
   starter → navigate to `SessionPage`.
3. `pages/SessionPage.tsx` — chat + push-to-talk + voice/text toggle + timer
   (counts from 0, gentle suggestion to end at 4 min) + "End" button.

### 3.5 Stage 3 readiness criteria
- On the home page I see the catalog, filter by modes.
- I select "Café" (role-play) → Tom greets with the first reply "Welcome! Are
  you ready to order?" → the dialogue stays in the waiter's character.
- I select grammar "Past Simple" → Grace asks questions prompting Past Simple.
- All 4 modes work, 3 characters are distinguishable by style.

---

## Stage 4 — Session end, assessment (radar), and history

**Goal:** on completion — radar assessment + errors + new words, saving to
SQLite, results screen, history screen.

### 4.1 Database
- Dependencies: `sqlmodel`, `aiosqlite`.
- `app/db/database.py` — init, session factory.
- `app/db/models.py`:
  - `Session` — id, created_at, topic_id, mode, character, duration_sec,
    radar_json.
  - `Message` — id, session_id, role, text, created_at.
  - `Error` — id, session_id, type, original, correction, note.
  - `NewWord` — id, session_id, word, translation.
- On session start — write to `Session`, on each message — to `Message`.

### 4.2 Evaluator
- `app/evaluator/evaluator.py`:
  - `async def evaluate(messages: list[dict]) -> EvaluationResult`.
  - Prompt (draft from stage 0): pass the full history, ask to return JSON:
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
         "note": "short explanation in Russian"}
      ],
      "new_words": [
        {"word": "...", "translation": "..."}
      ],
      "comment": "1-2 sentences in Russian"
    }
    ```
  - JSON validation (pydantic `EvaluationResult` schema), retry on invalid
    (1 retry with a clarified prompt).
- `routers/dialog.py`: `POST /api/dialog/end {session_id}` → call evaluator →
  save to DB → return `EvaluationResult`.

### 4.3 Frontend — results screen
1. `pages/ResultPage.tsx`:
   - Radar: `recharts` (RadarChart) on 4 axes.
   - Error list: table (type | was | became | explanation).
   - New words: list (word — translation).
   - Teacher comment.
   - "Repeat" / "Home" buttons.
2. On "End" in `SessionPage` → `POST /api/dialog/end` → navigate to
   `ResultPage` with data.

### 4.4 Frontend — history screen
1. `pages/HistoryPage.tsx` — list of sessions (date, mode, topic, mini-radar,
   duration) from `GET /api/sessions`.
2. Click → `SessionDetailPage` — full dialogue + assessment.
3. On the home page — cumulative statistics: number of sessions, total time,
   mini-chart of average radar dynamics by week (`recharts` LineChart).

### 4.5 API additions
- `GET /api/sessions` — list (with pagination, last 50).
- `GET /api/sessions/{id}` — session with messages, errors, words, radar.
- `GET /api/stats/summary` — overall statistics + weekly series.

### 4.6 Stage 4 readiness criteria
- I run a session → "End" → see radar + errors with Russian explanations +
  new words + comment.
- I reload the page → the session is in history, I can open and view the
  dialogue.
- On the home page — statistics updated.

---

## Stage 5 — Polish and DX

**Goal:** bring it to a state of "pleasant to use every day".

### 5.1 UX improvements
- Gentle suggestion to end at ~4 min: the teacher says "Let's wrap up…" —
  triggered on the backend by the session timer (pass a wrap_up flag into the
  system prompt, or a separate injected reply).
- Visual state indication: recording / recognizing / thinking / voicing — on
  the push-to-talk button.
- Chat auto-scroll.
- Theming (dark/light) — optional.

### 5.2 Stability
- Error handling: LLM unavailable → clear message in chat.
- Timeouts on all external calls (LLM, STT, TTS).
- Retry for evaluator on invalid JSON (already in 4.2).
- Limit history length in the prompt (last N replies, to avoid overflowing the
  context).

> Deferred optimizations and improvements are moved to `docs/todo.md`
> (streaming LLM, worker preloading, VAD, Whisper base, etc.)

### 5.3 DX and startup
- `Makefile` or `just` file: `make dev` → starts backend and frontend in
  parallel.
- `backend/.env.example` with example variables.
- `README.md` — instructions: install uv, install dependencies, run ollama
  cloud (link/token), `make dev`.
- `scripts/bench_*.py` — kept from stage 0, described in README.

### 5.4 Tests
- Unit: `test_dialog_manager.py`, `test_evaluator.py` (mock LLM, check JSON
  parsing, retry), `test_catalog.py`.
- Smoke: `scripts/smoke_test.py` — starts a test session, runs a text reply,
  checks the response; optionally a voice one with pre-recorded audio.

### 5.5 Stage 5 readiness criteria
- `make dev` starts everything with one command.
- README is sufficient for another person to run the project.
- Smoke test passes.
- The user path "chose a topic → spoke → got an assessment → saw it in
  history" works without errors.

---

## Stage summary

| Stage | Result | Key artifact |
|-------|--------|--------------|
| 0 | Measurements, model selection | `docs/decisions.md`, bench scripts |
| 1 | Text dialogue, 1 topic | FastAPI + React skeleton, chat works |
| 2 | Voice push-to-talk | STT + TTS, voice dialogue |
| 3 | Catalog, 4 modes, 3 characters | Topic selection, all modes |
| 4 | Assessment, DB, history | Radar, errors, session history |
| 5 | Polish, startup, tests | make dev, README, smoke test |

## Dependencies between stages

```
0 ─► 1 ─► 2 ─► 3 ─► 4 ─► 5
       (1 can be shown without 2-5)
            (2 can be shown without 3-5)
                 (3 extends 1-2)
                      (4 requires 3)
```

## Effort estimate (rough, approximate)

| Stage | Work volume |
|-------|-------------|
| 0 | 0.5–1 day |
| 1 | 1–2 days |
| 2 | 2–3 days |
| 3 | 2–3 days |
| 4 | 3–4 days |
| 5 | 1–2 days |
| **Total** | **~10–15 days** part-time |

## Open questions (for stage 0)

- Full list of ollama cloud models — need to obtain from the environment.
- What audio format from the browser (webm/opus) and whether conversion to wav
  is needed for faster-whisper (likely yes — via `av` or `pydub`).
- ollama cloud limits: rate limit, max context — check and account for in
  history truncation.
- Silero vs Piper: if Silero en-voice quality is acceptable — take it (easier
  pip install); if not — Piper.
