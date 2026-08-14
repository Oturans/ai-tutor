# Эксперимент: macOS `say` для TTS

## Контекст

TTS через Silero занимает 2.1–5.8 сек на типичный ответ, что делает диалог слишком медленным.
Цель — проверить, сможет ли встроенная macOS-команда `say` заменить Silero для локальной разработки.

## Решения

| Параметр | Значение |
|---|---|
| Движок | `/usr/bin/say` (macOS) |
| Голос | `Alex` (по умолчанию), настраивается через `SAY_VOICE` |
| Fallback | Silero остаётся для Linux/Docker |
| Переключатель | `TTS_ENGINE=silero\|say` в `.env` |

## Архитектура

```text
.env:
  TTS_ENGINE=say
  SAY_VOICE=Alex

main.py:
  if settings.tts_engine == "say":
      app.state.tts = SaySynthesizer(voice=settings.say_voice)
  else:
      app.state.tts = TTSSynthesizer(...)
```

## Файлы

- `backend/app/tts/say_synth.py` — новый класс `SaySynthesizer`
- `backend/app/config.py` — добавить `tts_engine`, `say_voice`
- `backend/.env.example` — добавить `TTS_ENGINE`, `SAY_VOICE`
- `backend/app/main.py` — выбор движка по конфигу
- `backend/app/tts/synth.py` — не трогать (Silero fallback)

## Реализация

`say_synth.py`:

```python
class SaySynthesizer:
    def __init__(self, voice: str = "Alex") -> None:
        self._voice = voice

    async def synthesize(self, text: str) -> bytes:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._sync_synthesize, text)

    def _sync_synthesize(self, text: str) -> bytes:
        proc = subprocess.run(
            ["say", "-v", self._voice, "-o", "-", text],
            capture_output=True,
            check=True,
        )
        aiff_bytes = proc.stdout
        audio = AudioSegment.from_file(io.BytesIO(aiff_bytes), format="aiff")
        audio = audio.set_frame_rate(16000).set_channels(1)
        buf = io.BytesIO()
        audio.export(buf, format="wav")
        return buf.getvalue()
```

## Benchmark

```bash
say -v '?' | grep en
time say -v Alex -o /tmp/test.aiff "Hello, how are you today?"
time say -v Samantha -o /tmp/test.aiff "I'm pretty good, thank you for asking!"
```

## Ожидаемый результат

- TTS: 2.1–5.8 сек → ~100–300 мс
- Общее время ответа: ~7.8 сек → ~2.0–2.5 сек
- Качество: роботизированное, но понятное для A1-A2

## Риски

| Риск | Митигация |
|---|---|
| `say` не работает на Linux/Docker | fallback на Silero |
| Качество неприемлемо | вернуть `TTS_ENGINE=silero` |
| AIFF decode медленный | оптимизировать через WAV pipe/ffmpeg |

## Порядок работы

1. Benchmark голосов и формата
2. Реализовать `SaySynthesizer`
3. Добавить config/env
4. Подключить в `main.py`
5. Запустить приложение с `TTS_ENGINE=say`
6. Сравнить perf-лог `/tmp/ai-tutor-perf.jsonl`
7. Принять решение: оставить `say`, попробовать другой голос, или вернуть Silero/Piper
