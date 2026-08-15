# Improvement plan: risks / bugs + UX

## Context

Remainders from `docs/plan.md` (stage 5), `TODO.md` and `docs/todo.md`,
filtered by priority. Goal: close real risks, bugs, and the most noticeable UX
problems.

## Stage 1 — Quick security and resource fixes

### 1.1 Audio size limit (`docs/todo.md` TODO-12)

**Problem:** `backend/app/routers/dialog.py:85` reads the whole multipart file
without a limit → OOM.

**Solution:**
- Import `settings` from `app.config`.
- After `audio_bytes = await audio_file.read()` check
  `len(audio_bytes) > settings.max_audio_size`.
- Return `413 Request Entity Too Large`.

**Files:**
- `backend/app/routers/dialog.py`
- `backend/tests/test_dialog.py`

**Acceptance criteria:** audio >10MB → 413, nothing crashes.

### 1.2 `useRecorder` cleanup on unmount (`docs/todo.md` TODO-8)

**Problem:** `frontend/src/hooks/useRecorder.ts` does not stop the
`MediaStream` on unmount.

**Solution:**
- Add a `useEffect` cleanup:
  ```ts
  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach(t => t.stop())
      mediaRecorderRef.current?.stop()
    }
  }, [])
  ```

**Files:**
- `frontend/src/hooks/useRecorder.ts`

**Acceptance criteria:** on leaving the session page the microphone indicator
in the browser goes off.

## Stage 2 — Backend stability

### 2.1 `_truncate` should clear in-memory history (`docs/todo.md` TODO-7)

**Problem:** `_sessions[session_id]` grows indefinitely, though only the last
N go to the LLM.

**Solution:**
- In `respond_text` after `_truncate(history)` replace `history` in-place:
  ```python
  truncated = self._truncate(history)
  history[:] = truncated
  ```
- Similarly in `wrap_up` (if system instructions are added there).

**Files:**
- `backend/app/dialog/manager.py`

**Acceptance criteria:** `_sessions[session_id]` does not exceed
`MAX_HISTORY_MESSAGES + 1`.

### 2.2 Preload STT/TTS workers (`docs/todo.md` TODO-2)

**Problem:** Workers start lazily, the first voice request waits ~12 sec.

**Solution:**
- In `main.py` lifespan after creating `whisper`/`tts` call:
  ```python
  try:
      await app.state.whisper._ensure_worker()
      await app.state.tts._ensure_worker()
  except Exception as exc:
      logger.warning("Failed to preload workers: %s", exc)
  ```
- Add a config flag `PRELOAD_WORKERS=true|false` (default `true`).

**Files:**
- `backend/app/main.py`
- `backend/app/config.py`
- `backend/.env.example`

**Acceptance criteria:** the backend starts slower, but the first voice request
responds faster. A worker crash does not break startup.

## Stage 3 — UX

### 3.1 "End" button confirmation (`TODO.md` UX-1)

**Problem:** An accidental click immediately triggers wrap-up + assessment.

**Solution:**
- In `handleEnd` add `window.confirm('End the session? The result will be
  saved to history.')`.
- On cancel — exit without changes.

**Files:**
- `frontend/src/pages/SessionPage.tsx`

**Acceptance criteria:** click "End" → confirm → only after OK does the
assessment run.

### 3.2 "Not completed" badge in SessionDetailPage (`TODO.md` UX-3)

**Problem:** For a session without `ended_at` the page simply does not show the
assessment — unclear why.

**Solution:**
- Check `session.ended_at`.
- If `null` — show a badge "Session not completed · assessment unavailable".
- Hide/dim the radar, errors, new words blocks.

**Files:**
- `frontend/src/pages/SessionDetailPage.tsx`
- `frontend/src/index.css`

**Acceptance criteria:** an uncompleted session in history is clearly marked.

## Checks

After each stage:

```bash
cd backend && uv run pytest -q
cd backend && uv run ruff check .
cd frontend && npm test -- --run
cd frontend && npm run lint && npm run build
```

After all stages (if ollama is available):

```bash
make smoke
```

## Order of work

1. Stage 1.1 + 1.2
2. Stage 2.1 + 2.2
3. Stage 3.1 + 3.2
4. Final commit
