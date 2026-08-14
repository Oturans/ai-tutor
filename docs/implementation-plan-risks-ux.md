# План доработок: риски / баги + UX

## Контекст

Остатки из `docs/plan.md` (этап 5), `TODO.md` и `docs/todo.md`, отфильтрованы по приоритету.
Цель: закрыть реальные риски, баги и наиболее заметные UX-проблемы.

## Этап 1 — Быстрые фиксы безопасности и ресурсов

### 1.1 Лимит размера аудио (`docs/todo.md` TODO-12)

**Проблема:** `backend/app/routers/dialog.py:85` читает весь multipart-файл без лимита → OOM.

**Решение:**
- Импортировать `settings` из `app.config`.
- После `audio_bytes = await audio_file.read()` проверить `len(audio_bytes) > settings.max_audio_size`.
- Вернуть `413 Request Entity Too Large`.

**Файлы:**
- `backend/app/routers/dialog.py`
- `backend/tests/test_dialog.py`

**Acceptance criteria:** аудио >10MB → 413, ничего не падает.

### 1.2 Cleanup `useRecorder` при unmount (`docs/todo.md` TODO-8)

**Проблема:** `frontend/src/hooks/useRecorder.ts` не останавливает `MediaStream` при размонтировании.

**Решение:**
- Добавить `useEffect` cleanup:
  ```ts
  useEffect(() => {
    return () => {
      streamRef.current?.getTracks().forEach(t => t.stop())
      mediaRecorderRef.current?.stop()
    }
  }, [])
  ```

**Файлы:**
- `frontend/src/hooks/useRecorder.ts`

**Acceptance criteria:** при уходе со страницы сессии индикатор микрофона в браузере гаснет.

## Этап 2 — Стабильность бэкенда

### 2.1 `_truncate` должен чистить in-memory историю (`docs/todo.md` TODO-7)

**Проблема:** `_sessions[session_id]` растёт бесконечно, хотя в LLM уходит только последние N.

**Решение:**
- В `respond_text` после `_truncate(history)` заменить `history` in-place:
  ```python
  truncated = self._truncate(history)
  history[:] = truncated
  ```
- Аналогично в `wrap_up` (если там добавляются системные инструкции).

**Файлы:**
- `backend/app/dialog/manager.py`

**Acceptance criteria:** `_sessions[session_id]` не превышает `MAX_HISTORY_MESSAGES + 1`.

### 2.2 Предзагрузка STT/TTS-воркеров (`docs/todo.md` TODO-2)

**Проблема:** Воркеры стартуют лениво, первый голосовой запрос ждёт ~12 сек.

**Решение:**
- В `main.py` lifespan после создания `whisper`/`tts` вызвать:
  ```python
  try:
      await app.state.whisper._ensure_worker()
      await app.state.tts._ensure_worker()
  except Exception as exc:
      logger.warning("Failed to preload workers: %s", exc)
  ```
- Добавить конфиг-флаг `PRELOAD_WORKERS=true|false` (по умолчанию `true`).

**Файлы:**
- `backend/app/main.py`
- `backend/app/config.py`
- `backend/.env.example`

**Acceptance criteria:** backend стартует дольше, но первый голосовой запрос отвечает быстрее. Падение воркера не ломает старт.

## Этап 3 — UX

### 3.1 Подтверждение кнопки «Завершить» (`TODO.md` UX-1)

**Проблема:** Случайный клик сразу вызывает wrap-up + оценку.

**Решение:**
- В `handleEnd` добавить `window.confirm('Завершить занятие? Результат будет сохранён в истории.')`.
- При отмене — выход без изменений.

**Файлы:**
- `frontend/src/pages/SessionPage.tsx`

**Acceptance criteria:** клик «Завершить» → confirm → только после OK идёт оценка.

### 3.2 Бейдж «Не завершено» в SessionDetailPage (`TODO.md` UX-3)

**Проблема:** Для сессии без `ended_at` страница просто не показывает оценку — непонятно почему.

**Решение:**
- Проверять `session.ended_at`.
- Если `null` — показать бейдж «Сессия не завершена · оценка недоступна».
- Скрыть/затенить блоки радара, ошибок, новых слов.

**Файлы:**
- `frontend/src/pages/SessionDetailPage.tsx`
- `frontend/src/index.css`

**Acceptance criteria:** незавершённая сессия в истории явно помечена.

## Проверки

После каждого этапа:

```bash
cd backend && uv run pytest -q
cd backend && uv run ruff check .
cd frontend && npm test -- --run
cd frontend && npm run lint && npm run build
```

После всех этапов (при наличии ollama):

```bash
make smoke
```

## Порядок работы

1. Этап 1.1 + 1.2
2. Этап 2.1 + 2.2
3. Этап 3.1 + 3.2
4. Итоговый коммит
