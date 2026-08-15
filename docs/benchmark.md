# Benchmark — performance

## Environment
- **Machine:** Intel Core i9-9980HK (x86_64), macOS
- **STT:** faster-whisper tiny (CPU, int8) — persistent subprocess worker
- **TTS:** Silero v3_en (CPU) — persistent subprocess worker
- **LLM:** glm-5.2:cloud (ollama cloud, OpenAI-compatible API)
- **Measurement date:** 12 Aug 2026

## Results after optimization (persistent workers)

### 1. LLM Text Dialog (cloud glm-5.2:cloud)
Full round-trip: send text → get reply.

| min | avg | p50 | p95 | max |
|-----|-----|-----|-----|-----|
| 1.50s | 2.53s | 2.06s | 3.94s | 3.94s |

### 2. Voice Full Pipeline (STT + LLM + TTS, warm workers)

| min | avg | p50 | p95 | max |
|-----|-----|-----|-----|-----|
| 2.77s | 4.60s | 3.09s | 10.11s | 10.11s |

First request (cold start — model loading): ~12.7 sec.
Subsequent (warm): 2.8–5.7 sec.

## Comparison before and after optimization

| Metric | Before (cold workers) | After (persistent) | Speedup |
|--------|-----------------------|---------------------|---------|
| LLM text round-trip | 2.43s | 2.06s | ~1.2x |
| Voice full (min) | 10.87s | 2.77s | **3.9x** |
| Voice full (p50) | 32.88s | 3.09s | **10.6x** |
| Voice full (avg) | 25.65s | 4.60s | **5.6x** |

## Time breakdown (estimate, warm)

| Stage | Time |
|-------|------|
| STT (recognizing 4-sec audio, model in memory) | ~0.8 sec |
| LLM (cloud round-trip) | ~2.1 sec |
| TTS (voicing a short phrase, model in memory) | ~0.3 sec |
| **Total (warm)** | **~3.2 sec** |

## What was done

**Before:** each voice request started new subprocesses for STT and TTS, which
reloaded the models (~3.5s STT + ~4.0s TTS = ~7.5s of empty latency per
request).

**After:** persistent workers start once (lazily, on the first request) and
keep the models in memory. Subsequent requests use the already-loaded models
via a stdin/stdout pipe protocol.

Protocol:
- STT: `{"audio_len": N}\n` + N bytes of audio → `{"text": "..."}\n`
- TTS: `{"text": "...", "speaker": "en_0"}\n` → `{"audio_len": N}\n` + N bytes
  of WAV
- Shutdown: `{"cmd": "shutdown"}\n`

## Further optimization points

| # | What | Expected effect | Complexity |
|---|------|-----------------|-----------|
| 1 | Streaming LLM (TTFB — show text as it generates) | -1.0s perceived latency | medium |
| 2 | Whisper beam_size=1 instead of 5 | -0.2s | low |
| 3 | Preload workers at backend startup (not lazy) | first request ~7s faster | low |
| 4 | TTS on GPU (unavailable on Intel Mac) | — | — |
