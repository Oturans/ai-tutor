#!/usr/bin/env python3
"""STT worker subprocess — reads webm/wav from stdin, writes transcript to stdout.

Protocol:
  - stdin: raw audio bytes (webm/opus or wav)
  - stdout: JSON {"text": "recognized text"} or {"error": "message"}
"""
from __future__ import annotations

import io
import json
import os
import sys

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")


def main() -> None:
    audio_bytes = sys.stdin.buffer.read()
    try:
        from pydub import AudioSegment
        import soundfile as sf

        from faster_whisper import WhisperModel
        import numpy as np

        model = WhisperModel("tiny", device="cpu", compute_type="int8")
        audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
        audio = audio.set_frame_rate(16000).set_channels(1)
        buf = io.BytesIO()
        audio.export(buf, format="wav")
        buf.seek(0)
        samples_np, _ = sf.read(buf)
        samples_np = samples_np.astype(np.float32)

        segments, info = model.transcribe(samples_np, language="en", beam_size=5)
        text = "".join(segment.text for segment in segments).strip()
        sys.stdout.write(json.dumps({"text": text}))
        sys.stdout.flush()
    except Exception as exc:
        sys.stdout.write(json.dumps({"error": str(exc)}))
        sys.stdout.flush()


if __name__ == "__main__":
    main()