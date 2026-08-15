# Технический долг и UX-улучшения

## Технический долг

| # | Замечание | Файл | Почему это долг | Статус |
|---|---|---|---|---|
| 0 | Избыточные debug-логи в STT (`transcriber.py`, `worker.py`) | `backend/app/stt/transcriber.py`, `backend/app/stt/worker.py` | Добавлены для отладки оптимизаций faster-whisper. Нужно либо убрать, либо перевести под `LOG_LEVEL=DEBUG`, чтобы не засорять прод-логи. | 🟡 |
| 1 | `datetime.utcnow()` всё ещё используется в моделях и `end_session` | `backend/app/db/models.py`, `backend/app/dialog/manager.py` | Устаревший API, вызывает `DeprecationWarning`. Переход на `timezone.utc` требует Alembic-миграции, чтобы не ломать существующие naive-записи и расчёт `duration_sec`. | ✅ |
| 2 | Ручной парсинг `radar_json` дублируется в `sessions.py` и `stats.py` | `backend/app/routers/sessions.py`, `backend/app/routers/stats.py` | Логика повторяется. Стоит вынести `_parse_radar` в shared utility или computed field. | 🟡 |
| 3 | `session_id` в `StartSessionRequest` может конфликтовать с существующим PK | `backend/app/schemas.py`, `backend/app/dialog/manager.py` | Клиент задаёт ID. Нет проверки уникальности перед использованием. | 🟡 |
| 4 | Отсутствие frontend-тестов для новых компонентов и страниц | `frontend/src/components/*`, `frontend/src/pages/*` | В проекте нет vitest/testing-library, новые экраны не покрыты тестами. | ✅ |
| 5 | `backend/app/evaluator/__init__.py` пустой | `backend/app/evaluator/__init__.py` | Можно экспортировать `Evaluator`, `EvaluationResult` и т.д. для удобного импорта. | 🟢 |
| 6 | Размер frontend-через Vite warning (>500 KB) | `frontend/vite.config.ts` | `recharts` увеличивает бандл. Нужен code splitting или поднятие лимита. | 🟡 |
| 7 | В `dialog_voice` убран подробный `logger.info` с разбивкой по этапам | `backend/app/routers/dialog.py` | Сейчас логируется только `total` и transcript. Для production-диагностики нужно вернуть form/stt/llm/tts/audio размеры или заменить на структурированный лог. | 🟡 |
| 8 | Возможная утечка `_stderr_file` при пересоздании STT-worker | `backend/app/stt/transcriber.py` | `_stderr_file` открывается в `_ensure_worker`, но при авто-рестарте в `transcribe` старый файл может остаться незакрытым. Нужно закрывать/отменять старую задачу перед открытием новых. | 🟡 |

## UX-улучшения

| # | Замечание | Файл | Почему это UX | Статус |
|---|---|---|---|---|
| 1 | Кнопка «Завершить» в SessionPage не имеет подтверждения | `frontend/src/pages/SessionPage.tsx` | Случайное нажатие сразу завершает сессию и оценивает. | 🟡 |
| 2 | `ResultPage` не сохраняет `topic` в `sessionStorage` fallback | `frontend/src/pages/ResultPage.tsx` | При reload по прямой ссылке теряется topic, хотя он сейчас и не используется. | 🟢 |
| 3 | `SessionDetailPage` для незавершённой сессии показывает пустую оценку | `frontend/src/pages/SessionDetailPage.tsx` | Если `ended_at === null`, radar пустой — нужен бейдж «не завершено». | 🟡 |
| 4 | `StatsPage` не показывает график при одной сессии | `frontend/src/pages/StatsPage.tsx` | `progressData.length > 1` скрывает график. Можно показать placeholder. | 🟢 |
| 5 | `ErrorTable` использует индекс как key | `frontend/src/components/ErrorTable.tsx` | Для статичных данных ок, но лучше composite key. | 🟢 |
| 6 | `ResultPage` и `SessionDetailPage` дублируют layout | `frontend/src/pages/ResultPage.tsx`, `frontend/src/pages/SessionDetailPage.tsx` | Можно вынести shared `EvaluationView`. | 🟢 |

## Завершённые задачи

- ✅ Валидация `limit` в `/sessions` (`1..200`)
- ✅ `topic_title_ru` в API сессий
- ✅ Покрытие тестами `/dialog/end`, `/stats/summary`, `/sessions/*`, `DialogManager.end_session`, stats helpers
- ✅ График прогресса на StatsPage
- ✅ Детальная страница сессии
- ✅ Группировка ошибок по типу
- ✅ Улучшенная статистика (`avg_overall`, `avg_duration_sec`, `last_session_at`, `progress`)
