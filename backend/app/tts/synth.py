from __future__ import annotations

import asyncio
import base64
import json
import os
from pathlib import Path


WORKER_PATH = Path(__file__).parent / "worker.py"


class TTSSynthesizer:
    def __init__(self, language: str = "en", speaker: str = "en_0") -> None:
        self._language = language
        self._speaker = speaker
        self._env = {**os.environ, "KMP_DUPLICATE_LIB_OK": "TRUE"}

    async def synthesize(self, text: str) -> bytes:
        proc = await asyncio.create_subprocess_exec(
            sys_executable(),
            str(WORKER_PATH),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=self._env,
        )
        req = json.dumps({"text": text, "speaker": self._speaker})
        stdout, stderr = await proc.communicate(input=req.encode())
        if proc.returncode != 0:
            return b""
        # Check if output is JSON error (small) or WAV (large, starts with RIFF)
        if stdout[:4] == b"RIFF":
            return stdout
        return b""


def sys_executable() -> str:
    import sys

    return sys.executable