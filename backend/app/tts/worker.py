#!/usr/bin/env python3
"""TTS worker subprocess — reads text from stdin, writes WAV audio to stdout.

Protocol:
  - stdin: JSON {"text": "...", "speaker": "en_0"}
  - stdout: raw WAV bytes or JSON {"error": "message"}
"""
from __future__ import annotations

import io
import json
import os
import sys
import wave

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")


def main() -> None:
    raw = sys.stdin.buffer.read()
    try:
        req = json.loads(raw)
        text = req.get("text", "")
        speaker = req.get("speaker", "en_0")
        sample_rate = 24000

        import torch
        import numpy as np

        model, _ = torch.hub.load(
            "snakers4/silero-models:master",
            "silero_tts",
            language="en",
            speaker="v3_en",
            trust_repo=True,
        )
        model.to(torch.device("cpu"))
        audio = model.apply_tts(text=text, speaker=speaker, sample_rate=sample_rate)
        audio_np = audio.detach().cpu().numpy()

        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sample_rate)
            w.writeframes((audio_np * 32767).astype(np.int16).tobytes())
        sys.stdout.buffer.write(buf.getvalue())
        sys.stdout.buffer.flush()
    except Exception as exc:
        sys.stdout.buffer.write(json.dumps({"error": str(exc)}).encode())
        sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()