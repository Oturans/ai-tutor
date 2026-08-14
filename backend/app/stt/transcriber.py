from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from pathlib import Path

WORKER_PATH = Path(__file__).parent / "worker.py"
logger = logging.getLogger("ai-tutor.stt")


class WhisperTranscriber:
    def __init__(
        self,
        model_name: str = "tiny",
        device: str = "auto",
        compute_type: str = "int8",
        timeout: float = 60.0,
    ) -> None:
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type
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
            "--model", self._model_name,
            "--device", self._device,
            "--compute-type", self._compute_type,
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
                raise RuntimeError("STT worker closed stderr before ready")
            if b"ready" in line:
                return

    async def transcribe(self, audio_bytes: bytes) -> str:
        async with self._lock:
            try:
                proc = await self._ensure_worker()
            except Exception as exc:
                logger.warning("[stt] worker start failed: %s", exc)
                self._proc = None
                return ""

            # Health-check: if worker died between requests, recreate.
            if proc.returncode is not None:
                logger.warning("[stt] worker dead (rc=%s), restarting", proc.returncode)
                self._proc = None
                try:
                    proc = await self._ensure_worker()
                except Exception as exc:
                    logger.warning("[stt] worker restart failed: %s", exc)
                    self._proc = None
                    return ""

            assert proc.stdin is not None
            assert proc.stdout is not None

            req_line = (json.dumps({"audio_len": len(audio_bytes)}) + "\n").encode()
            try:
                proc.stdin.write(req_line)
                proc.stdin.write(audio_bytes)
                await proc.stdin.drain()
            except (BrokenPipeError, ConnectionResetError) as exc:
                logger.warning("[stt] worker pipe broken on write: %s", exc)
                self._proc = None
                return ""

            try:
                resp_line = await asyncio.wait_for(proc.stdout.readline(), timeout=self._timeout)
                data = json.loads(resp_line.decode())
                if "error" in data:
                    logger.warning("[stt] worker returned error: %s", data["error"])
                    return ""
                return data.get("text", "")
            except (asyncio.TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
                logger.warning("[stt] worker response failed: %s", exc)
                self._proc = None
                return ""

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
