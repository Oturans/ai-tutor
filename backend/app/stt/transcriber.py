from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path


WORKER_PATH = Path(__file__).parent / "worker.py"


class WhisperTranscriber:
    def __init__(self, model_name: str = "tiny", device: str = "auto", compute_type: str = "int8") -> None:
        self._model_name = model_name
        self._device = device
        self._compute_type = compute_type
        self._env = {**os.environ, "KMP_DUPLICATE_LIB_OK": "TRUE"}

    async def transcribe(self, audio_bytes: bytes) -> str:
        proc = await asyncio.create_subprocess_exec(
            sys_executable(),
            str(WORKER_PATH),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=self._env,
        )
        stdout, stderr = await proc.communicate(input=audio_bytes)
        if proc.returncode != 0:
            return ""
        try:
            data = json.loads(stdout.decode())
            if "error" in data:
                return ""
            return data.get("text", "")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return ""


def sys_executable() -> str:
    import sys

    return sys.executable