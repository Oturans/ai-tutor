# Experiment: macOS `say` for TTS

## Context

TTS via Silero takes 2.1–5.8 sec for a typical reply, making the dialogue too
slow. Goal — check whether the built-in macOS `say` command can replace Silero
for local development.

## Decisions

| Parameter | Value |
|---|---|
| Engine | `/usr/bin/say` (macOS) |
| Voice | `Alex` (default), configurable via `SAY_VOICE` |
| Fallback | Silero remains for Linux/Docker |
| Switch | `TTS_ENGINE=silero\|say` in `.env` |

## Architecture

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

## Files

- `backend/app/tts/say_synth.py` — new `SaySynthesizer` class
- `backend/app/config.py` — add `tts_engine`, `say_voice`
- `backend/.env.example` — add `TTS_ENGINE`, `SAY_VOICE`
- `backend/app/main.py` — engine selection by config
- `backend/app/tts/synth.py` — do not touch (Silero fallback)

## Implementation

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

## Expected result

- TTS: 2.1–5.8 sec → ~100–300 ms
- Total reply time: ~7.8 sec → ~2.0–2.5 sec
- Quality: robotic but understandable for A1-A2

## Risks

| Risk | Mitigation |
|------|-----------|
| `say` does not work on Linux/Docker | fallback to Silero |
| Quality unacceptable | return `TTS_ENGINE=silero` |
| AIFF decode slow | optimize via WAV pipe/ffmpeg |

## Order of work

1. Benchmark voices and format
2. Implement `SaySynthesizer`
3. Add config/env
4. Wire into `main.py`
5. Run the app with `TTS_ENGINE=say`
6. Compare the perf log `/tmp/ai-tutor-perf.jsonl`
7. Decide: keep `say`, try another voice, or return to Silero/Piper
