# Stage 1 — Detailed implementation plan
# Project skeleton + working dialogue (text + voice)

## Fixed decisions

| Parameter | Decision |
|-----------|----------|
| Backend | Python 3.11+, FastAPI, uvicorn |
| Python package manager | uv |
| Frontend | React + Vite + TypeScript, vanilla React (no router/store) |
| STT (local) | faster-whisper, tiny model (CTranslate2, Metal on macOS) |
| TTS (local) | Silero TTS (en, via pip) |
| LLM (cloud) | ollama cloud — URL/token/model via .env |
| Sessions | session_id = uuid, stored in localStorage on the frontend, history in-memory on the backend |
| Speech input | Push-to-talk (MediaRecorder) |
| Topic/character | Emma, free talk, "My family" (hardcoded in code) |
| Startup | Makefile |
| Voice in stage 1 | Yes, full (combine stages 1+2) |

---

## Project structure (final)

```
ai-tutor/
  backend/
    pyproject.toml
    .env.example
    app/
      __init__.py
      main.py                # FastAPI app, CORS, routers, lifespan (model loading)
      config.py              # settings from .env
      schemas.py             # Pydantic models
      llm/
        __init__.py
        client.py            # async ollama cloud client
        prompts.py           # Emma system prompt
      dialog/
        __init__.py
        manager.py           # DialogManager — session history, context assembly
      stt/
        __init__.py
        transcriber.py       # WhisperTranscriber — faster-whisper
      tts/
        __init__.py
        synth.py             # TTSSynthesizer — Silero
      routers/
        __init__.py
        dialog.py            # POST /api/dialog/message (text)
                            # POST /api/dialog/voice (voice)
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
        client.ts            # fetch wrappers
      hooks/
        useRecorder.ts       # MediaRecorder push-to-talk
      components/
        Chat.tsx             # message list
        MessageInput.tsx     # text input
        PushToTalkButton.tsx # record button
        ModeToggle.tsx       # text/voice toggle
      types.ts               # types (Message, Session)
  docs/
    spec.md
    plan.md
    plan-stage-1.md          # this file
    decisions.md             # appears after measurements/checks
  Makefile
  .gitignore
```

---

## Step 1 — Project initialization and base structure

### 1.1 Root files
- Create `.gitignore`: `__pycache__/`, `.venv/`, `node_modules/`, `dist/`,
  `.env`, `*.pyc`, `backend/.env`, Silero/Whisper models in cache (specify
  paths).
- Create `Makefile` (see step 8).
- `git init`, first commit.

### 1.2 Backend — initialization
- `uv init backend` (creates pyproject.toml).
- Dependencies (via `uv add`):
  - runtime: `fastapi`, `uvicorn[standard]`, `httpx`, `pydantic`,
    `python-dotenv`, `faster-whisper`, `silero` (or `silero-tts` — confirm the
    package name), `numpy`, `soundfile`, `pydub`, `av`.
  - dev: `pytest`, `pytest-asyncio`, `httpx` (for tests).
- Create the `backend/app/...` directory structure per the scheme above.
- `backend/.env.example`:
  ```
  OLLAMA_BASE_URL=http://localhost:11434/v1
  OLLAMA_API_KEY=ollama
  OLLAMA_MODEL=gemma3:4b
  WHISPER_MODEL=tiny
  WHISPER_DEVICE=auto          # auto/cpu/gpu — on macOS auto→Metal
  WHISPER_COMPUTE_TYPE=int8    # fine for tiny
  TTS_LANGUAGE=en
  CORS_ORIGINS=http://localhost:5173
  ```
- `backend/.env` — a copy of .env.example with real values (in .gitignore).

### 1.3 Frontend — initialization
- `npm create vite@latest frontend -- --template react-ts`.
- Dependencies: only Vite defaults for now. Later `recharts` (at stage 4).
- In `vite.config.ts` — proxy `/api` → `http://localhost:8000` (so the
  frontend reaches the backend without CORS hacks; but we also enable CORS on
  the backend for reliability).
- Create the `frontend/src/...` structure per the scheme.

### 1.4 Step 1 check
- `make dev-backend` starts FastAPI on :8000, `GET /api/health` →
  `{"status":"ok"}`.
- `make dev-frontend` starts Vite on :5173, I see the default React page.

---

## Step 2 — Backend configuration

### 2.1 config.py
- `Settings` class (pydantic-settings or manual .env loading via
  python-dotenv).
- Fields: `ollama_base_url`, `ollama_api_key`, `ollama_model`,
  `whisper_model`, `whisper_device`, `whisper_compute_type`, `tts_language`,
  `cors_origins` (list from a comma-separated string).
- Singleton `settings` instance.

### 2.2 schemas.py
- `DialogTextRequest`: `session_id: str`, `text: str`.
- `DialogTextResponse`: `session_id: str`, `reply: str`,
  `user_transcript: str | None`.
- `DialogVoiceResponse`: `session_id: str`, `user_transcript: str`,
  `reply_text: str`, `audio_url: str`.
- `HealthResponse`: `status: str`.
- `MessageRole`: enum `user` / `assistant`.

### 2.3 Step 2 check
- Importing `app.config.settings` works, variables are read from .env.

---

## Step 3 — LLM client (ollama cloud)

### 3.1 llm/client.py
- `OllamaClient` class:
  - `__init__`: takes base_url, api_key, model; creates an
    `httpx.AsyncClient` with a 60 sec timeout.
  - `async def chat(messages: list[dict], temperature: float = 0.7) -> str`:
    - POST `{base_url}/chat/completions` (OpenAI-compatible ollama endpoint).
    - Body: `{"model": ..., "messages": ..., "temperature": ...,
      "stream": false}`.
    - Header: `Authorization: Bearer {api_key}`.
    - Parsing: `response.json()["choices"][0]["message"]["content"]`.
  - `async def close()` — close the httpx client.
- Error handling: `httpx.TimeoutException`, `httpx.HTTPError` → custom
  `LLMError("LLM unavailable: ...")`.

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
- `STARTER_REPLIES` — dict with a ready first reply in case we need to show
  the start immediately (e.g. "Hi! Do you have a big family? Tell me about
  them!"). Can be unused for now — start the dialogue with the user's greeting
  and let Emma reply first to empty input, or the user writes first.

### 3.3 Step 3 check
- Test: `async def test_ollama_chat()` — send a simple prompt, verify a string
  reply comes back. Run manually (needs ollama cloud access).

---

## Step 4 — Dialog Manager

### 4.1 dialog/manager.py
- `class DialogManager`:
  - `_sessions: dict[str, list[dict]]` — in-memory store (session_id → list of
    messages in OpenAI format `[{role, content}]`).
  - `def start_session(session_id: str, topic: str = "My family")`:
    - Initializes history: `[{role: "system", content:
      emma_system_prompt(topic)}]`.
    - Optionally adds the assistant's starter reply (returned separately, NOT
      added to the LLM history as a user message).
  - `async def respond_text(session_id: str, user_text: str) -> str`:
    - Checks the session exists (if not — starts with the default topic "My
      family").
    - Adds `{role: "user", content: user_text}` to history.
    - Calls `ollama_client.chat(history)`.
    - Adds `{role: "assistant", content: reply}` to history.
    - Returns reply.
  - `def get_history(session_id: str) -> list[dict]` — for debugging/tests.
  - History limit: last 20 messages + system prompt (to avoid overflowing the
    gemma3:4b context).

### 4.2 Session creation
- Sessions are created lazily: on the first request with an unknown
  `session_id` — `start_session()` automatically.
- A separate `POST /api/dialog/start` endpoint is NOT needed at stage 1 (topic
  is hardcoded). The frontend generates a uuid and sends it directly.

### 4.3 Tests (tests/test_dialog_manager.py)
- Mock `OllamaClient` (via dependency injection or monkeypatch):
  - `test_start_session_creates_history_with_system_prompt` — after
    start_session the history has a system message.
  - `test_respond_text_adds_user_and_assistant_messages` — after respond_text
    the history has 2 new messages.
  - `test_unknown_session_auto_starts` — a request with an unknown id does not
    fail, creates a session.
  - `test_history_truncation` — after 25 messages the prompt keeps the system
    message + the last 20.

### 4.4 Step 4 check
- `pytest backend/tests/test_dialog_manager.py` — green.

---

## Step 5 — STT (faster-whisper)

### 5.1 stt/transcriber.py
- `class WhisperTranscriber`:
  - `__init__(model_name, device, compute_type)`:
    - `from faster_whisper import WhisperModel`
    - `self._model = WhisperModel(model_name, device=device,
      compute_type=compute_type)`
    - Model loading happens here (first run downloads the model ~75MB for
      tiny).
  - `async def transcribe(audio_bytes: bytes, sample_rate: int = 16000) -> str`:
    - Convert input audio (webm/opus from browser) → 16kHz mono wav:
      - Option A: `pydub.AudioSegment.from_file(io.BytesIO(audio_bytes))` →
        `set_frame_rate(16000).set_channels(1)`.
      - Option B: `av` (faster, no ffmpeg dependency in Python).
      - Start with pydub (simpler), if slow — switch to av.
      - Requires ffmpeg installed in the system (on macOS `brew install
        ffmpeg`).
    - `segments, _ = self._model.transcribe(wav_array, language="en")`
    - Concatenate segment texts, return the string.
  - Run in an `async` wrapper: faster-whisper is synchronous, so wrap it in
    `asyncio.to_thread()` to avoid blocking the event loop.

### 5.2 Model lifecycle
- In `main.py` via `lifespan` (FastAPI):
  ```python
  @asynccontextmanager
  async def lifespan(app):
      # load models at startup
      app.state.whisper = WhisperTranscriber(...)
      app.state.tts = TTSSynthesizer(...)
      app.state.llm = OllamaClient(...)
      app.state.dialog = DialogManager(app.state.llm)
      yield
      # cleanup
      await app.state.llm.close()
  ```
- Models are loaded ONCE at server startup, reused between requests.

### 5.3 Step 5 check
- Manually: record webm audio (can use the browser), send to `POST /api/stt`
  (temporary endpoint for testing) → get text. Or check as part of step 7.

---

## Step 6 — TTS (Silero)

### 6.1 tts/synth.py
- `class TTSSynthesizer`:
  - `__init__(language: str = "en")`:
    - `import torch`
    - `self._model, _ = torch.hub.load('snakers4/silero-models:master',
      'silero_tts', language=language, speaker='en_0'  # or en_1, en_2 —
      choose by quality)`
    - The model downloads on first call (~30MB).
    - `self._model.to(torch.device('cpu'))` — CPU is enough for A1-A2 short
      replies; if Metal is available — `torch.device('mps')`, but Silero on
      MPS can be unstable, start with CPU.
  - `async def synthesize(text: str) -> bytes`:
    - `audio = self._model.apply_tts(text=text, speaker="en_0",
      sample_rate=24000)`
    - Convert tensor → numpy → WAV bytes via `soundfile`:
      `sf.write(buf, audio.numpy(), 24000, format='WAV')`.
    - Return bytes.
  - Wrap in `asyncio.to_thread()` (torch is synchronous).
  - Limit: if the text is longer than ~500 chars — split into sentences and
    concatenate audio. At stage 1 replies are short, can skip.

### 6.2 Storing generated audio
- Option: return audio as base64 in the JSON response (`audio_base64` field).
  Simpler, no file storage. Downside — large response (~50KB per short
  reply).
- Option: save to `backend/audio_cache/{uuid}.wav`, serve `audio_url =
  /api/audio/{uuid}`. Cleaner for the frontend, but needs storage.
- **We choose**: base64 in JSON at stage 1 (simpler), switch to files at stage
  5 if needed.

### 6.3 Step 6 check
- Manually: `POST /api/tts` with body `{"text": "Hello, how are you?"}` →
  WAV audio, plays.

---

## Step 7 — API endpoints

### 7.1 routers/health.py
- `GET /api/health` → `{"status": "ok"}`.
- Test: `test_health.py` — `httpx.AsyncClient` + FastAPI `TestClient`, check
  200.

### 7.2 routers/dialog.py — text mode
- `POST /api/dialog/message`:
  - Request: `DialogTextRequest` (session_id, text).
  - Logic:
    1. `reply = await dialog_manager.respond_text(session_id, text)`.
    2. Return `DialogTextResponse(session_id, reply, None)`.
  - Error handling: `LLMError` → HTTP 503 with a message.

### 7.3 routers/dialog.py — voice mode
- `POST /api/dialog/voice`:
  - Request: multipart form-data: `audio` (file), `session_id` (form field).
  - Logic:
    1. `user_text = await whisper.transcribe(audio_bytes)` — recognized user
       text.
    2. If `user_text` is empty/garbage → return `{"session_id",
       "user_transcript": "", "reply_text": "", "audio_base64": "",
       "error": "Could not recognize speech"}` with HTTP 200 (not an error for
       the client, just ask to repeat).
    3. `reply_text = await dialog_manager.respond_text(session_id,
       user_text)`.
    4. `audio_bytes = await tts.synthesize(reply_text)`.
    5. `audio_base64 = base64.b64encode(audio_bytes).decode()`.
    6. Return `DialogVoiceResponse`: `{"session_id", "user_transcript":
       user_text, "reply_text": reply_text, "audio_base64": "..."}`.
  - Error handling: STT error → 500, LLM error → 503, TTS error → 200 with
    reply_text but no audio (fallback — text present, no voice).

### 7.4 main.py — assembly
- Import routers, `app.include_router(...)`.
- CORS middleware: `allow_origins=settings.cors_origins`.
- `lifespan` — model loading (steps 5.2, 6.1).
- Run: `uvicorn app.main:app --reload --port 8000`.

### 7.5 Step 7 check
- `curl -X POST http://localhost:8000/api/dialog/message -H "Content-Type:
  application/json" -d '{"session_id":"test1","text":"I have a sister"}'` →
  Emma reply in A1-A2 style.
- `curl -X POST http://localhost:8000/api/dialog/voice -F "audio=@test.webm"
  -F "session_id=test1"` → JSON with transcript + reply + audio_base64.

---

## Step 8 — Makefile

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

> On macOS for parallel startup you can use `make dev` with background, but
> two terminals are more reliable. At stage 5 we'll replace with `concurrently`
> or `honcho`.

---

## Step 9 — Frontend: session screen

### 9.1 types.ts
```typescript
interface Message {
  id: string;
  role: "user" | "assistant";
  text: string;
  audioBase64?: string;   // for voice replies
}
```

### 9.2 api/client.ts
- `async function sendText(sessionId: string, text: string):
  Promise<{reply: string}>` — POST `/api/dialog/message`.
- `async function sendVoice(sessionId: string, audioBlob: Blob):
  Promise<{userTranscript: string, replyText: string, audioBase64: string}>` —
  POST `/api/dialog/voice` (FormData).
- Base URL: `/api` (via vite proxy) or `http://localhost:8000/api` directly.

### 9.3 hooks/useRecorder.ts
- `function useRecorder()` → `{ isRecording, start, stop, error }`:
  - `start()`:
    - `navigator.mediaDevices.getUserMedia({ audio: true })`.
    - `new MediaRecorder(stream)` → `mimeType: "audio/webm; codecs=opus"`.
    - Collect chunks in `ondataavailable`.
    - Flag `isRecording = true`.
  - `stop(): Promise<Blob>`:
    - Stop the recorder, stream (tracks).
    - Concatenate chunks → Blob.
    - Flag `isRecording = false`.
    - Return Blob.
  - `error` — if getUserMedia is unavailable / denied.
  - Cleanup: `useEffect` cleanup stops the stream on unmount.

### 9.4 components/PushToTalkButton.tsx
- Props: `onRecordComplete: (blob: Blob) => void`, `disabled: boolean`,
  `isProcessing: boolean`.
- Behavior:
  - `onMouseDown` / `onTouchStart` → `recorder.start()`.
  - `onMouseUp` / `onMouseLeave` / `onTouchEnd` → `recorder.stop()` →
    `onRecordComplete(blob)`.
  - Button states:
    - idle → "Hold to speak" (microphone icon).
    - recording → "Recording…" (pulsing red).
    - processing → "Processing…" (spinner, disabled).
- Visual: minimal CSS, round button.

### 9.5 components/Chat.tsx
- Props: `messages: Message[]`.
- Render: message list, user — right, assistant — left.
- If a message has `audioBase64` → a "play" icon button (creates `<audio>`
  from the base64 data URL and plays it).
- Auto-scroll down on new messages (`useRef` + `useEffect`).

### 9.6 components/MessageInput.tsx
- Props: `onSend: (text: string) => void`, `disabled: boolean`.
- Textarea + "Send" button. Enter — send, Shift+Enter — newline.
- Clear after sending.

### 9.7 components/ModeToggle.tsx
- Props: `mode: "text" | "voice"`, `onChange`.
- Two tab buttons: "Text" / "Voice".
- Determines what to show at the bottom: MessageInput or PushToTalkButton.

### 9.8 App.tsx — wiring
- State:
  - `messages: Message[]`.
  - `mode: "text" | "voice"` (from localStorage, default "voice").
  - `sessionId: string` — from localStorage, if absent — `crypto.randomUUID()`
    → save.
  - `isProcessing: boolean`.
- On mount: send nothing, wait for the user's first reply. (Alternative:
  automatically request Emma's greeting — add later.)
- `handleSendText(text)`:
  1. Add a user message to `messages`.
  2. `isProcessing = true`.
  3. `const { reply } = await sendText(sessionId, text)`.
  4. Add an assistant message.
  5. `isProcessing = false`.
- `handleSendVoice(blob)`:
  1. `isProcessing = true`.
  2. `const { userTranscript, replyText, audioBase64 } = await
     sendVoice(sessionId, blob)`.
  3. Add a user message with `userTranscript`.
  4. Add an assistant message with `replyText` + `audioBase64`.
  5. Auto-play the reply: create `<audio>` from base64, `audio.play()`.
  6. `isProcessing = false`.
- Error handling: try/catch, show in chat as an assistant message with the
  error text ("Something went wrong, please try again").
- Layout:
  - Header: "AI English Tutor — Emma / My family".
  - Chat (fills the main area).
  - Bottom: ModeToggle + (MessageInput | PushToTalkButton).

### 9.9 vite.config.ts — proxy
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

### 9.10 Step 9 check
- Open `http://localhost:5173`.
- Text mode: type "I have a sister" → see Emma's reply.
- Voice mode: hold the button → speak → release → see my recognized text +
  Emma's text reply + hear the voice.
- Dialogue history is kept within the session, Emma remembers context (check:
  "I have a sister" → "She is 20" → Emma should connect to the previous).

---

## Step 10 — Tests and smoke check

### 10.1 Unit tests (backend/tests/)
- `test_health.py` — `GET /api/health` returns 200 + ok.
- `test_dialog_manager.py` (from step 4.3) — manager logic with mock LLM.
- Run: `cd backend && uv run pytest`.

### 10.2 Smoke check (manual)
- Full user path:
  1. `make install` → install dependencies.
  2. `make dev-backend` in one terminal.
  3. `make dev-frontend` in another.
  4. Open localhost:5173.
  5. Text: "Hello, my name is Ivan" → Emma reply.
  6. "I have a big family" → Emma reply with echo correction if there's an
     error.
  7. "My sister live in Moscow" → Emma echo: "Your sister lives in Moscow!
     What does she do?"
  8. Switch to voice → say "She is student" → get recognized text + reply +
     voice.
  9. Switch back to text — history is kept.
  10. Reload the page — new session (new uuid), empty history (expected for
      stage 1, DB at stage 4).

### 10.3 Stage 1 readiness criteria
- [ ] `make install` installs everything without errors.
- [ ] `make dev-backend` + `make dev-frontend` start the project.
- [ ] Text dialogue works: Emma replies in A1-A2 style, remembers context,
      echo-corrects critical errors.
- [ ] Voice dialogue works: push-to-talk → recognition → reply → voice.
- [ ] Text/voice switching works, history is shared.
- [ ] Dialog manager + health unit tests green.
- [ ] Smoke path (10.2) passes fully.

---

## System dependencies (external)

Before running, install:
- **Python 3.11+** — for the backend.
- **uv** — `curl -LsSf https://astral.sh/uv/install.sh | sh`.
- **Node.js 20+** — for the frontend.
- **ffmpeg** — for audio conversion (pydub): `brew install ffmpeg` on macOS.
- **ollama cloud access** — URL/token/model in `backend/.env`. (Local
  gemma3:4b also works as a dev fallback.)

Models download automatically on first run:
- Whisper tiny (~75 MB) — faster-whisper downloads to cache.
- Silero TTS en (~30 MB) — torch.hub downloads to cache.

---

## Risks and mitigation

| Risk | Mitigation |
|------|-----------|
| gemma3:4b (or cloud model) holds A1-A2 level / Russian insertions poorly | Try another prompt; if that doesn't help — try a bigger cloud model |
| faster-whisper on macOS slow without Metal | Measure; if >2 sec on 5 sec audio — try whisper.cpp or device=cpu with int8 |
| Silero en-voice sounds robotic | Try other speakers (en_0..en_4); if bad — switch to Piper |
| webm→wav conversion via pydub slow | Switch to `av` (PyAV) — faster, no ffmpeg in the system |
| Audio base64 in JSON too heavy | Switch to file storage + `GET /api/audio/{id}` |
| Browser denies microphone access (HTTPS requirement) | localhost works without HTTPS; for remote access later |

---

## What we do NOT do at stage 1 (explicitly)

- Topic catalog and topic selection — hardcoded Emma + My family.
- Character selection — only Emma.
- Database / session persistence — only in-memory.
- Assessment (radar, errors, new words) — stage 4.
- Screens: home, history, results — only the session screen.
- VAD (auto speech detection) — only push-to-talk.
- Frontend routing (React Router) — single page.
| Stop word handling | — |

## Effort estimate

| Step | Volume |
|------|--------|
| 1. Initialization | 0.5 day |
| 2. Configuration | 0.5 day |
| 3. LLM client | 0.5 day |
| 4. Dialog Manager + tests | 0.5 day |
| 5. STT (Whisper) | 0.5–1 day |
| 6. TTS (Silero) | 0.5 day |
| 7. API endpoints | 0.5 day |
| 8. Makefile | 0.25 day |
| 9. Frontend | 1–1.5 days |
| 10. Tests + smoke | 0.5 day |
| **Total** | **~5–6 days** |
