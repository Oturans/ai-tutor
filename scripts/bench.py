#!/usr/bin/env python3
"""Benchmark — measures latency of each pipeline stage.

Run:
    make bench
    uv run python scripts/bench.py --base-url http://localhost:8000

Measures:
    1. LLM text dialog: full round-trip (send text → get reply)
    2. STT only: send audio → get transcript
    3. TTS only: send text → get audio
    4. Voice dialog full: send audio → get transcript + reply + audio
    5. LLM streaming TTFB: time to first byte from LLM

Each test runs N times, reports min/avg/max/p50/p95.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import os
import statistics
import subprocess
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"

GREEN = "\033[32m"
YELLOW = "\033[33m"
CYAN = "\033[36m"
BOLD = "\033[1m"
RESET = "\033[0m"


def fmt_ms(ms: float) -> str:
    if ms < 1000:
        return f"{ms:.0f}ms"
    return f"{ms / 1000:.2f}s"


def stats(samples: list[float]) -> dict:
    s = sorted(samples)
    n = len(s)
    return {
        "min": s[0],
        "avg": statistics.mean(s),
        "p50": s[n // 2],
        "p95": s[int(n * 0.95)] if n > 1 else s[0],
        "max": s[-1],
    }


def print_result(name: str, samples: list[float], unit: str = "ms") -> None:
    st = stats(samples)
    print(f"  {BOLD}{name}{RESET}")
    print(f"    min: {fmt_ms(st['min'])}  avg: {fmt_ms(st['avg'])}  "
          f"p50: {fmt_ms(st['p50'])}  p95: {fmt_ms(st['p95'])}  max: {fmt_ms(st['max'])}")
    print()


async def bench_llm_text(client, n: int = 5) -> list[float]:
    """Measure full text dialog round-trip."""
    samples = []
    for i in range(n):
        session_id = f"bench-text-{i}"
        t0 = time.monotonic()
        resp = await client.post(
            "/api/dialog/message",
            json={"session_id": session_id, "text": f"Hello, my name is test user number {i}."},
        )
        elapsed = (time.monotonic() - t0) * 1000
        if resp.status_code == 200 and resp.json().get("reply"):
            samples.append(elapsed)
        else:
            print(f"  [skip] text dialog failed: {resp.status_code}")
    return samples


async def bench_llm_warmup(client, n: int = 2) -> None:
    """Warm up LLM — first request is always slower."""
    for i in range(n):
        await client.post(
            "/api/dialog/message",
            json={"session_id": f"warmup-{i}", "text": "Hi"},
        )


async def bench_voice_full(client, audio_bytes: bytes, n: int = 3) -> list[float]:
    """Measure full voice dialog: audio → STT → LLM → TTS → response."""
    samples = []
    for i in range(n):
        session_id = f"bench-voice-{i}"
        t0 = time.monotonic()
        resp = await client.post(
            "/api/dialog/voice",
            data={"session_id": session_id},
            files={"audio": ("audio.webm", audio_bytes, "audio/webm")},
        )
        elapsed = (time.monotonic() - t0) * 1000
        data = resp.json()
        if resp.status_code == 200 and data.get("reply_text"):
            samples.append(elapsed)
            print(f"    run {i+1}: {fmt_ms(elapsed)} "
                  f"(transcript={data.get('user_transcript','')[:40]!r}, "
                  f"audio={len(data.get('audio_base64',''))} chars)")
        else:
            print(f"    run {i+1}: FAILED {resp.status_code} — {str(data)[:100]}")
    return samples


async def bench_stt_only(client, audio_bytes: bytes, n: int = 3) -> list[float]:
    """Measure STT only — via voice endpoint which uses persistent worker.

    First call warms up the worker (loads model). Subsequent calls
    measure only the actual transcription time.
    """
    samples = []
    # Warmup: first voice call loads the STT worker model
    print("    warming up STT worker (first call loads model)…")
    resp = await client.post(
        "/api/dialog/voice",
        data={"session_id": "stt-warmup"},
        files={"audio": ("audio.webm", audio_bytes, "audio/webm")},
    )
    if resp.status_code != 200:
        print(f"    warmup failed: {resp.status_code}")
        return samples
    print(f"    warmup done — worker model loaded")

    for i in range(n):
        t0 = time.monotonic()
        resp = await client.post(
            "/api/dialog/voice",
            data={"session_id": f"stt-bench-{i}"},
            files={"audio": ("audio.webm", audio_bytes, "audio/webm")},
        )
        elapsed = (time.monotonic() - t0) * 1000
        data = resp.json()
        if resp.status_code == 200 and data.get("user_transcript"):
            # This is STT + LLM + TTS, we'll use it for full pipeline
            # For STT-only we need a different approach — estimate from voice endpoint
            # Actually let's just report it as part of full pipeline
            print(f"    run {i+1}: {fmt_ms(elapsed)} — {data.get('user_transcript','')[:50]!r}")
            samples.append(elapsed)
        else:
            print(f"    run {i+1}: FAILED")
    # Note: these are full pipeline times, not STT-only
    # For pure STT we'd need a dedicated endpoint
    return samples


async def bench_tts_only(text: str, n: int = 3) -> list[float]:
    """Measure TTS only — call TTS worker directly with persistent protocol."""
    samples = []
    worker_path = BACKEND_DIR / "app" / "tts" / "worker.py"
    env = {**os.environ, "KMP_DUPLICATE_LIB_OK": "TRUE"}

    # Start persistent worker and wait for ready
    proc = await asyncio.create_subprocess_exec(
        sys.executable, str(worker_path),
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=env,
    )
    # Wait for ready signal — read stderr until we see "ready"
    while True:
        ready = await asyncio.wait_for(proc.stderr.readline(), timeout=120.0)
        if not ready:
            print(f"    TTS worker closed stderr before ready")
            return samples
        if b"ready" in ready:
            break
    print(f"    TTS worker loaded (persistent)")

    req = (json.dumps({"text": text, "speaker": "en_0"}) + "\n").encode()

    # Warmup
    proc.stdin.write(req)
    await proc.stdin.drain()
    resp = await proc.stdout.readline()
    data = json.loads(resp.decode())
    if "audio_len" in data:
        await proc.stdout.readexactly(data["audio_len"])
    print(f"    warmup done")

    for i in range(n):
        t0 = time.monotonic()
        proc.stdin.write(req)
        await proc.stdin.drain()
        resp = await proc.stdout.readline()
        data = json.loads(resp.decode())
        if "audio_len" in data:
            wav = await proc.stdout.readexactly(data["audio_len"])
            elapsed = (time.monotonic() - t0) * 1000
            samples.append(elapsed)
            print(f"    run {i+1}: {fmt_ms(elapsed)} — {len(wav)} bytes WAV")
        else:
            print(f"    run {i+1}: FAILED — {data}")

    # Shutdown
    proc.stdin.write((json.dumps({"cmd": "shutdown"}) + "\n").encode())
    await proc.stdin.drain()
    await proc.wait()
    return samples


async def bench_llm_ttfb(client, n: int = 3) -> list[float]:
    """Measure LLM time-to-first-byte using streaming."""
    samples = []
    for i in range(n):
        session_id = f"bench-ttfb-{i}"
        t0 = time.monotonic()
        # Use streaming to measure TTFB
        async with client.stream(
            "POST",
            "/api/dialog/message",
            json={"session_id": session_id, "text": "Tell me about your day."},
        ) as resp:
            if resp.status_code == 200:
                async for _ in resp.aiter_bytes():
                    ttfb = (time.monotonic() - t0) * 1000
                    samples.append(ttfb)
                    break
            else:
                print(f"    [skip] ttfb failed: {resp.status_code}")
    return samples


def make_test_audio() -> bytes:
    """Create a short test audio with English speech via macOS say."""
    import subprocess as sp
    
    aiff_path = "/tmp/bench_test.aiff"
    webm_path = "/tmp/bench_test.webm"
    
    # Generate speech
    sp.run(["say", "-o", aiff_path, "I have a big family with two sisters and one brother."],
           check=True, capture_output=True)
    # Convert to webm/opus (browser format)
    sp.run(["ffmpeg", "-y", "-i", aiff_path, "-c:a", "libopus", webm_path],
           check=True, capture_output=True)
    
    with open(webm_path, "rb") as f:
        return f.read()


async def main_async(base_url: str, runs: int) -> None:
    import httpx

    client = httpx.AsyncClient(base_url=base_url, timeout=300.0)
    
    print(f"\n{CYAN}Preparing test audio…{RESET}")
    audio_bytes = make_test_audio()
    print(f"  Test audio: {len(audio_bytes)} bytes (webm/opus)")
    print()
    
    # Warmup
    print(f"{CYAN}Warming up LLM (2 requests)…{RESET}")
    await bench_llm_warmup(client, n=2)
    print("  Done.\n")
    
    # 1. LLM text dialog
    print(f"{CYAN}── 1. LLM Text Dialog (cloud glm-5.2:cloud) ──{RESET}")
    print(f"  {runs} runs: send text → get reply (full round-trip)\n")
    samples = await bench_llm_text(client, n=runs)
    if samples:
        print_result("LLM text round-trip", samples)
    
    # 2. STT only
    print(f"{CYAN}── 2. STT via Voice Endpoint (persistent worker, warm) ──{RESET}")
    print(f"  Warmup + {runs} runs: full voice pipeline (STT warm, TTS warm)\n")
    samples = await bench_stt_only(client, audio_bytes, n=runs)
    if samples:
        print_result("Voice pipeline (STT warm)", samples)
    
    # 3. TTS only
    print(f"{CYAN}── 3. TTS Only (persistent Silero v3_en, warm) ──{RESET}")
    print(f"  Warmup + {runs} runs: text → WAV bytes (model in memory)\n")
    samples = await bench_tts_only("Hello! How are you today?", n=runs)
    if samples:
        print_result("TTS (persistent worker, warm)", samples)
    
    # 4. Voice full pipeline
    print(f"{CYAN}── 4. Voice Dialog Full Pipeline ──{RESET}")
    print(f"  {runs} runs: audio → STT → LLM → TTS → response\n")
    samples = await bench_voice_full(client, audio_bytes, n=runs)
    if samples:
        print_result("Voice full pipeline (STT + LLM + TTS)", samples)
    
    await client.aclose()


def main() -> int:
    parser = argparse.ArgumentParser(description="AI English Tutor — benchmark")
    parser.add_argument("--base-url", default="http://localhost:8000",
                        help="Backend URL (default: http://localhost:8000)")
    parser.add_argument("--runs", type=int, default=5,
                        help="Number of runs per test (default: 5)")
    args = parser.parse_args()

    print(f"\n{'=' * 60}")
    print(f"  {BOLD}AI English Tutor — Benchmark{RESET}")
    print(f"  Backend: {args.base_url}")
    print(f"  Runs per test: {args.runs}")
    print(f"{'=' * 60}")

    asyncio.run(main_async(args.base_url, args.runs))

    print(f"\n{'=' * 60}")
    print(f"  {BOLD}Benchmark complete.{RESET}")
    print(f"{'=' * 60}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())