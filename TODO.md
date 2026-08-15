# Technical debt and UX improvements

## Technical debt

| # | Note | File | Why it is debt | Status |
|---|---|---|---|---|
| 0 | Excessive debug logs in STT (`transcriber.py`, `worker.py`) | `backend/app/stt/transcriber.py`, `backend/app/stt/worker.py` | Added to debug faster-whisper optimizations. Should be removed or moved under `LOG_LEVEL=DEBUG` to avoid cluttering production logs. | 🟡 |
| 1 | `datetime.utcnow()` still used in models and `end_session` | `backend/app/db/models.py`, `backend/app/dialog/manager.py` | Deprecated API, raises `DeprecationWarning`. Moving to `timezone.utc` requires an Alembic migration to avoid breaking existing naive records and `duration_sec` calculation. | ✅ |
| 2 | Manual `radar_json` parsing duplicated in `sessions.py` and `stats.py` | `backend/app/routers/sessions.py`, `backend/app/routers/stats.py` | Logic repeats. Should extract `_parse_radar` into a shared utility or computed field. | 🟡 |
| 3 | `session_id` in `StartSessionRequest` can conflict with an existing PK | `backend/app/schemas.py`, `backend/app/dialog/manager.py` | The client sets the ID. No uniqueness check before use. | 🟡 |
| 4 | No frontend tests for new components and pages | `frontend/src/components/*`, `frontend/src/pages/*` | No vitest/testing-library in the project, new screens are not covered by tests. | ✅ |
| 5 | `backend/app/evaluator/__init__.py` is empty | `backend/app/evaluator/__init__.py` | Could export `Evaluator`, `EvaluationResult`, etc. for convenient imports. | 🟢 |
| 6 | Frontend Vite warning about bundle size (>500 KB) | `frontend/vite.config.ts` | `recharts` increases the bundle. Needs code splitting or a raised limit. | 🟡 |
| 7 | In `dialog_voice` the detailed `logger.info` with per-stage breakdown was removed | `backend/app/routers/dialog.py` | Only `total` and transcript are logged now. For production diagnostics, restore form/stt/llm/tts/audio sizes or replace with a structured log. | 🟡 |
| 8 | Possible `_stderr_file` leak when the STT worker is recreated | `backend/app/stt/transcriber.py` | `_stderr_file` is opened in `_ensure_worker`, but on auto-restart in `transcribe` the old file may stay open. Should close/cancel the old task before opening new ones. | 🟡 |

## UX improvements

| # | Note | File | Why it is UX | Status |
|---|---|---|---|---|
| 1 | The "End" button in SessionPage has no confirmation | `frontend/src/pages/SessionPage.tsx` | An accidental click immediately ends the session and assesses it. | 🟡 |
| 2 | `ResultPage` does not save `topic` in `sessionStorage` fallback | `frontend/src/pages/ResultPage.tsx` | On a direct-link reload the topic is lost, though it is currently unused. | 🟢 |
| 3 | `SessionDetailPage` shows an empty assessment for an unfinished session | `frontend/src/pages/SessionDetailPage.tsx` | If `ended_at === null`, the radar is empty — needs a "not completed" badge. | 🟡 |
| 4 | `StatsPage` does not show a chart with a single session | `frontend/src/pages/StatsPage.tsx` | `progressData.length > 1` hides the chart. Could show a placeholder. | 🟢 |
| 5 | `ErrorTable` uses the index as key | `frontend/src/components/ErrorTable.tsx` | Fine for static data, but a composite key is better. | 🟢 |
| 6 | `ResultPage` and `SessionDetailPage` duplicate layout | `frontend/src/pages/ResultPage.tsx`, `frontend/src/pages/SessionDetailPage.tsx` | Could extract a shared `EvaluationView`. | 🟢 |

## Completed tasks

- ✅ `limit` validation in `/sessions` (`1..200`)
- ✅ `topic_title_ru` in the sessions API
- ✅ Test coverage for `/dialog/end`, `/stats/summary`, `/sessions/*`, `DialogManager.end_session`, stats helpers
- ✅ Progress chart on StatsPage
- ✅ Session detail page
- ✅ Error grouping by type
- ✅ Improved statistics (`avg_overall`, `avg_duration_sec`, `last_session_at`, `progress`)
