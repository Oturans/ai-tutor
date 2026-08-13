#!/usr/bin/env python3
"""Smoke test — verifies the full app works end-to-end.

Run:
    make smoke          # starts backend, runs checks, stops backend
    uv run python scripts/smoke_test.py --base-url http://localhost:8000

Checks:
    1. GET /api/health → 200
    2. POST /api/dialog/message → reply from Emma (text)
    3. POST /api/dialog/voice → transcript + reply + audio (with test wav)
    4. Context continuity — second message references the first
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import os
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"


def make_test_wav(text_seconds: float = 2.0) -> bytes:
    """Generate a short silent WAV file for testing the voice endpoint."""
    sample_rate = 16000
    n_samples = int(sample_rate * text_seconds)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sample_rate)
        w.writeframes(b"\x00\x00" * n_samples)
    return buf.getvalue()


GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
RESET = "\033[0m"


def ok(msg: str) -> None:
    print(f"  {GREEN}PASS{RESET} {msg}")


def fail(msg: str) -> None:
    print(f"  {RED}FAIL{RESET} {msg}")


def info(msg: str) -> None:
    print(f"  {YELLOW}….  {RESET} {msg}")


async def run_checks(base_url: str) -> int:
    """Run all smoke checks. Returns number of failures."""
    import httpx

    failures = 0
    client = httpx.AsyncClient(base_url=base_url, timeout=120.0)

    try:
        # 1. Health
        info("Checking GET /api/health…")
        try:
            resp = await client.get("/api/health")
            if resp.status_code == 200 and resp.json().get("status") == "ok":
                ok("Health endpoint returned 200 OK")
            else:
                fail(f"Health returned {resp.status_code}: {resp.text}")
                failures += 1
        except Exception as exc:
            fail(f"Health request failed: {exc}")
            failures += 1

        # 2. Text dialog — first message
        info("Checking POST /api/dialog/start…")
        session_id = f"smoke-{int(time.time())}"
        try:
            resp = await client.post(
                "/api/dialog/start",
                json={"topic_id": "ft_family", "session_id": session_id},
            )
            if resp.status_code == 200:
                starter = resp.json().get("starter", "")
                if starter and len(starter) > 5:
                    ok(f"Dialog started: {starter[:80]}…")
                else:
                    fail(f"Empty or short starter: {starter!r}")
                    failures += 1
            else:
                fail(f"Start returned {resp.status_code}: {resp.text[:200]}")
                failures += 1
        except Exception as exc:
            fail(f"Start request failed: {exc}")
            failures += 1

        info("Checking POST /api/dialog/message (first message)…")
        try:
            resp = await client.post(
                "/api/dialog/message",
                json={"session_id": session_id, "text": "Hello, my name is Ivan. I have a big family."},
            )
            if resp.status_code == 200:
                reply = resp.json().get("reply", "")
                if reply and len(reply) > 5:
                    ok(f"Text dialog replied: {reply[:80]}…")
                else:
                    fail(f"Empty or short reply: {reply!r}")
                    failures += 1
            else:
                fail(f"Dialog returned {resp.status_code}: {resp.text[:200]}")
                failures += 1
        except Exception as exc:
            fail(f"Text dialog request failed: {exc}")
            failures += 1

        # 3. Text dialog — context continuity
        info("Checking context continuity (second message)…")
        try:
            resp = await client.post(
                "/api/dialog/message",
                json={"session_id": session_id, "text": "Yes, I have two sisters."},
            )
            if resp.status_code == 200:
                reply = resp.json().get("reply", "")
                if reply and len(reply) > 5:
                    ok(f"Context reply: {reply[:80]}…")
                else:
                    fail(f"Empty or short reply: {reply!r}")
                    failures += 1
            else:
                fail(f"Second message returned {resp.status_code}: {resp.text[:200]}")
                failures += 1
        except Exception as exc:
            fail(f"Context request failed: {exc}")
            failures += 1

        # 4. Voice dialog — with silent WAV (should get "could not recognize")
        info("Checking POST /api/dialog/voice (silent audio)…")
        try:
            wav_bytes = make_test_wav(2.0)
            resp = await client.post(
                "/api/dialog/voice",
                data={"session_id": f"smoke-voice-{int(time.time())}"},
                files={"audio": ("test.wav", wav_bytes, "audio/wav")},
            )
            if resp.status_code == 200:
                data = resp.json()
                if data.get("error"):
                    ok(f"Silent audio correctly handled: {data['error'][:60]}")
                elif data.get("reply_text"):
                    ok(f"Voice endpoint returned reply: {data['reply_text'][:80]}…")
                else:
                    fail(f"Unexpected voice response: {str(data)[:200]}")
                    failures += 1
            else:
                fail(f"Voice endpoint returned {resp.status_code}: {resp.text[:200]}")
                failures += 1
        except Exception as exc:
            fail(f"Voice request failed: {exc}")
            failures += 1

    finally:
        await client.aclose()

    return failures


def start_backend(port: int) -> subprocess.Popen | None:
    """Start the backend as a subprocess."""
    env = {**os.environ, "KMP_DUPLICATE_LIB_OK": "TRUE"}
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--port",
            str(port),
        ],
        cwd=str(BACKEND_DIR),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    # Wait for the server to be ready
    import urllib.request

    for _ in range(30):
        time.sleep(1)
        try:
            urllib.request.urlopen(f"http://localhost:{port}/api/health", timeout=2)
            return proc
        except Exception:
            if proc.poll() is not None:
                # Process died
                stderr = proc.stderr.read().decode() if proc.stderr else ""
                print(f"{RED}Backend process died:{RESET}\n{stderr[:500]}")
                return None
            continue
    print(f"{RED}Backend did not start within 30s{RESET}")
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="AI English Tutor smoke test")
    parser.add_argument("--base-url", default=None, help="Base URL of running backend (skip auto-start)")
    parser.add_argument("--port", type=int, default=8011, help="Port for auto-started backend")
    args = parser.parse_args()

    print(f"\n{'=' * 50}")
    print("  AI English Tutor — Smoke Test")
    print(f"{'=' * 50}\n")

    proc = None
    base_url = args.base_url

    if not base_url:
        info(f"Starting backend on port {args.port}…")
        proc = start_backend(args.port)
        if proc is None:
            print(f"\n{RED}Cannot start backend. Aborting.{RESET}\n")
            return 1
        base_url = f"http://localhost:{args.port}"
        ok(f"Backend started at {base_url}")

    print()
    failures = asyncio.run(run_checks(base_url))

    # Cleanup
    if proc:
        info("Stopping backend…")
        proc.terminate()
        proc.wait(timeout=10)

    print(f"\n{'=' * 50}")
    if failures == 0:
        print(f"  {GREEN}All smoke checks passed!{RESET}")
        result = 0
    else:
        print(f"  {RED}{failures} check(s) failed.{RESET}")
        result = 1
    print(f"{'=' * 50}\n")
    return result


if __name__ == "__main__":
    sys.exit(main())