#!/usr/bin/env python3
"""Persistent TTS worker — loads Silero once, serves multiple requests.

Protocol (binary over stdin/stdout):
  Request:  UTF-8 JSON line: {"text": "...", "speaker": "en_0"}\n
  Response: UTF-8 JSON line: {"audio_len": <int>}\n
            followed by <audio_len> raw WAV bytes
            OR {"error": "..."}\n if no audio_len
  Shutdown: {"cmd": "shutdown"}\n or EOF on stdin
"""
from __future__ import annotations

import io
import json
import os
import sys
import wave

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")


def main() -> None:
    import argparse

    import numpy as np
    import torch

    parser = argparse.ArgumentParser()
    parser.add_argument("--language", default="en")
    parser.add_argument("--speaker", default="en_0")
    args = parser.parse_args()

    model, _ = torch.hub.load(
        "snakers4/silero-models:master",
        "silero_tts",
        language=args.language,
        speaker="v3_en",
        trust_repo=True,
    )
    model.to(torch.device("cpu"))
    sample_rate = 24000
    sys.stderr.write("TTS worker ready\n")
    sys.stderr.flush()

    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer

    while True:
        line = stdin.readline()
        if not line:
            break
        try:
            req = json.loads(line.decode())
            if req.get("cmd") == "shutdown":
                break
            text = req.get("text", "")
            speaker = req.get("speaker", "en_0")
            if not text.strip():
                stdout.write((json.dumps({"error": "empty text"}) + "\n").encode())
                stdout.flush()
                continue

            audio = model.apply_tts(text=text, speaker=speaker, sample_rate=sample_rate)
            audio_np = audio.detach().cpu().numpy()

            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(sample_rate)
                w.writeframes((audio_np * 32767).astype(np.int16).tobytes())
            wav_bytes = buf.getvalue()

            stdout.write((json.dumps({"audio_len": len(wav_bytes)}) + "\n").encode())
            stdout.flush()
            stdout.write(wav_bytes)
            stdout.flush()
        except Exception as exc:
            stdout.write((json.dumps({"error": str(exc)}) + "\n").encode())
            stdout.flush()


if __name__ == "__main__":
    main()
