from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from pathlib import Path

WORKER_PATH = Path(__file__).parent / "worker.py"
logger = logging.getLogger("ai-tutor.tts")


class TTSSynthesizer:
    def __init__(self, language: str = "en", speaker: str = "en_0", timeout: float = 60.0) -> None:
        self._language = language
        self._speaker = speaker
        self._timeout = timeout
        self._proc: asyncio.subprocess.Process | None = None
        self._lock = asyncio.Lock()
        self._env = {**os.environ, "KMP_DUPLICATE_LIB_OK": "TRUE"}

    async def _ensure_worker(self) -> asyncio.subprocess.Process:
        if self._proc is not None and self._proc.returncode is None:
            return self._proc
        self._proc = await asyncio.create_subprocess_exec(
            sys.executable,
            str(WORKER_PATH),
            "--language", self._language,
            "--speaker", self._speaker,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=self._env,
        )
        await self._wait_ready()
        return self._proc

    async def _wait_ready(self) -> None:
        assert self._proc is not None
        assert self._proc.stderr is not None
        while True:
            line = await asyncio.wait_for(self._proc.stderr.readline(), timeout=120.0)
            if not line:
                raise RuntimeError("TTS worker closed stderr before ready")
            if b"ready" in line:
                return

    async def synthesize(self, text: str) -> bytes:
        async with self._lock:
            try:
                proc = await self._ensure_worker()
            except Exception as exc:
                logger.warning("[tts] worker start failed: %s", exc)
                self._proc = None
                return b""

            # Health-check: if worker died between requests, recreate.
            if proc.returncode is not None:
                logger.warning("[tts] worker dead (rc=%s), restarting", proc.returncode)
                self._proc = None
                try:
                    proc = await self._ensure_worker()
                except Exception as exc:
                    logger.warning("[tts] worker restart failed: %s", exc)
                    self._proc = None
                    return b""

            assert proc.stdin is not None
            assert proc.stdout is not None

            req_line = (json.dumps({"text": text, "speaker": self._speaker}) + "\n").encode()
            try:
                proc.stdin.write(req_line)
                await proc.stdin.drain()
            except (BrokenPipeError, ConnectionResetError) as exc:
                logger.warning("[tts] worker pipe broken on write: %s", exc)
                self._proc = None
                return b""

            try:
                resp_line = await asyncio.wait_for(proc.stdout.readline(), timeout=self._timeout)
                data = json.loads(resp_line.decode())
                if "error" in data:
                    logger.warning("[tts] worker returned error: %s", data["error"])
                    return b""

                audio_len = data.get("audio_len", 0)
                if audio_len <= 0:
                    return b""
                wav_bytes = await asyncio.wait_for(proc.stdout.readexactly(audio_len), timeout=self._timeout)
                return wav_bytes
            except (asyncio.TimeoutError, json.JSONDecodeError, UnicodeDecodeError, asyncio.IncompleteReadError) as exc:
                logger.warning("[tts] worker response failed: %s", exc)
                self._proc = None
                return b""

    async def stop(self) -> None:
        if self._proc is not None and self._proc.returncode is None:
            try:
                assert self._proc.stdin is not None
                self._proc.stdin.write((json.dumps({"cmd": "shutdown"}) + "\n").encode())
                await self._proc.stdin.drain()
                await asyncio.wait_for(self._proc.wait(), timeout=10.0)
            except (asyncio.TimeoutError, BrokenPipeError):
                self._proc.kill()
        self._proc = None
