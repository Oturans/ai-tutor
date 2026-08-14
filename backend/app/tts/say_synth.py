from __future__ import annotations

import asyncio
import subprocess
import tempfile
from pathlib import Path


class SaySynthesizer:
    """TTS via macOS built-in `say` command.

    Outputs WAV 16kHz mono directly, no conversion needed.
    Falls back to returning empty bytes if `say` is unavailable or fails.
    """

    def __init__(self, voice: str = "Alex") -> None:
        self._voice = voice

    async def synthesize(self, text: str) -> bytes:
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._sync_synthesize, text)

    def _sync_synthesize(self, text: str) -> bytes:
        if not text.strip():
            return b""

        # `say -o -` writes nothing on macOS (likely writes to stderr), so we
        # use a temporary file instead.
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            subprocess.run(
                [
                    "say",
                    "-v", self._voice,
                    "--file-format", "WAVE",
                    "--data-format", "I16@16000",
                    "-o", str(tmp_path),
                    text,
                ],
                capture_output=True,
                check=True,
                text=True,
            )
            return tmp_path.read_bytes()
        except (subprocess.CalledProcessError, FileNotFoundError, OSError):
            return b""
        finally:
            try:
                tmp_path.unlink()
            except OSError:
                pass

    async def stop(self) -> None:
        pass
