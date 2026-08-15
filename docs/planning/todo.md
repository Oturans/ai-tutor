# TODO — optimizations and improvements

Tasks deferred to the future. They do not block the main stages, but improve
UX and performance.

## Performance

### TODO-1: Streaming LLM + TTS by sentence (pipeline)

**Priority:** medium
**Stage:** after stage 3 (when the catalog and modes are ready)

**Problem:** Currently the LLM generates the full reply, then TTS voices it
entirely. The user waits ~5 sec in silence before the sound starts.

**Solution — Option B (pipeline):**
1. LLM streams tokens via SSE/WebSocket to the frontend (text appears
   immediately).
2. On the backend, accumulate tokens until the end of a sentence (`.!?`).
3. Each ready sentence is immediately sent to TTS.
4. Audio chunks are sent to the frontend as they become ready.
5. The frontend plays them sequentially without pauses.

**Effect:**
- Time to first sound: ~2 sec (instead of ~5 sec now)
- Text in chat: ~1.5 sec (instead of ~5 sec)
- Total time is the same, but perceived 2.5x faster

**What is needed:**
- Backend: streaming endpoint (SSE or WebSocket) instead of a JSON response
- LLM client: `stream: true` in the Ollama API, read tokens as they arrive
- TTS: call on each sentence, don't wait for the full reply
- Frontend: EventSource/WebSocket, progressive text display, sequential audio
  chunk playback

**Complexity:** medium
**Dependencies:** SSE/WebSocket infrastructure on the backend and frontend

---

### TODO-2: Preload workers at backend startup

**Priority:** low
**Stage:** can be done at any time

**Problem:** The first voice request waits ~12 sec (loading Whisper and Silero
models). Currently workers start lazily.

**Solution:** In `lifespan` call `whisper._ensure_worker()` and
`tts._ensure_worker()` immediately at backend startup.

**Effect:** First request ~3 sec instead of ~12 sec. Cost — the backend starts
~8 sec slower.

**Complexity:** low (5 lines of code)

---

### TODO-3: Whisper beam_size=1

**Priority:** low
**Stage:** can be done at any time

**Problem:** `beam_size=5` gives accuracy but adds ~200ms.

**Solution:** Try `beam_size=1` (greedy decoding). Measure recognition quality
on A1-A2 speech.

**Effect:** -200ms on STT (from 1.2s to ~1.0s).

**Complexity:** trivial (1 line)

---

## UX

### TODO-4: Visual indication of processing stages

**Priority:** medium
**Stage:** stage 5 (polish)

**Problem:** On a voice request the button shows "Processing…" without detail
on what is happening.

**Solution:** Show stages on the button/in chat:
- "Listening…" (recording)
- "Recognizing…" (STT)
- "Thinking…" (LLM)
- "Speaking…" (TTS)

With streaming (TODO-1) this becomes natural — text appears during "Thinking",
sound starts on "Speaking".

**Complexity:** low

---

### TODO-5: Automatic end-of-speech detection (VAD)

**Priority:** low
**Stage:** after stage 3

**Problem:** Push-to-talk requires pressing a button. Inconvenient for long
dialogues.

**Solution:** Voice Activity Detection — auto-start recording on voice,
auto-stop on silence (~1 sec of silence = end of reply).

**Complexity:** medium (Web Audio API + VAD library on the frontend)

---

## Quality

### TODO-6: Try Whisper base instead of tiny

**Priority:** low

**Problem:** Whisper tiny sometimes errs on accented A1-A2 speech ("I have" →
"I pray for", "two brothers" → "to browser tool").

**Solution:** Replace the model with `base` (~150MB instead of ~75MB). Measure
latency — if it stays <1.5s, keep it.

**Effect:** Better recognition of non-standard pronunciation.

**Complexity:** trivial (1 line + measurement)

---

## Bugs from code review (deferred)

### TODO-7: BUG-2 — _truncate does not clear history memory

**Priority:** low
**Complexity:** low

**Problem:** `_truncate` creates a new list for the LLM prompt, but the
original `_sessions[session_id]` keeps growing. After 100 replies all 100 are
held in memory, though only 20 go to the LLM.

**Fix:** truncate `_sessions[session_id]` itself in `respond_text` after
append, not just the prompt.

---

### TODO-8: BUG-5 — useRecorder has no cleanup on unmount

**Priority:** medium
**Complexity:** trivial

**Problem:** `frontend/src/hooks/useRecorder.ts` — if the component unmounts
during recording, the stream is not stopped. `getTracks().stop()` is only
called in `stop()`, not in the useEffect cleanup. The microphone stays active.

**Fix:** add a `useEffect` cleanup:
```typescript
useEffect(() => {
  return () => {
    streamRef.current?.getTracks().forEach(t => t.stop())
  }
}, [])
```

---

### TODO-9: BUG-6 — PushToTalkButton disabled always false

**Priority:** low
**Complexity:** trivial

**Problem:** `frontend/src/App.tsx:83` — `disabled={false}` hardcoded. The
`disabled` prop is not used, real blocking is via `isProcessing` in
`handleDown`. Confusing.

**Fix:** `disabled={isProcessing}` or remove the `disabled` prop entirely.

---

### TODO-10: RISK-1 — Worker crashed, error not logged

**Priority:** medium
**Complexity:** low

**Problem:** `transcriber.py:48-51` and `synth.py:48-50` — if the worker
crashes, the error is caught, `self._proc = None`, an empty string is
returned. The user sees "Could not recognize speech" or a reply without audio,
but the logs have no reason. The worker can crash due to OOM, segfault, or bad
audio.

**Fix:** log the error via `logger.warning` before returning the empty string.
In transcriber and synth.

---

### TODO-11: RISK-2 — No worker health-check before writing

**Priority:** medium
**Complexity:** low

**Problem:** `transcriber.py:46-58` — after `_ensure_worker` only
`returncode is None` is checked at creation. If the worker died between
requests, `proc.stdin.write` gets a BrokenPipeError, but `readline()` will wait
for a 60 sec timeout.

**Fix:** check `proc.returncode is None` before `write`, and if the process is
dead — recreate (`self._proc = None; _ensure_worker()`).

---

### TODO-12: RISK-3 — No limit on uploaded audio size

**Priority:** low
**Complexity:** trivial

**Problem:** `backend/app/routers/dialog.py:43` —
`audio_bytes = await audio_file.read()` reads the whole file into memory
without a limit. A 1GB file can be sent → OOM.

**Fix:** check `content-length` or `len(audio_bytes) > MAX_AUDIO_SIZE` (e.g.
10MB) → 413 Request Entity Too Large.

---

### TODO-13: RISK-4 — BrokenPipeError not caught on write

**Priority:** low
**Complexity:** trivial

**Problem:** `transcriber.py:57-58` and `synth.py:55-56` —
`proc.stdin.write` + `drain` are not wrapped in try/except. If the worker
died, there will be a `BrokenPipeError` that is not caught in
`except (asyncio.TimeoutError, json.JSONDecodeError, UnicodeDecodeError)`.

**Fix:** add `BrokenPipeError` and `ConnectionResetError` to the except.
