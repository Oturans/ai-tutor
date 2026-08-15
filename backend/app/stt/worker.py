#!/usr/bin/env python3
"""Persistent STT worker — loads Whisper once, serves multiple requests.

Protocol (binary over stdin/stdout):
  Request:  UTF-8 JSON line: {"audio_len": <int>}\n
            followed by <audio_len> raw audio bytes
  Response: UTF-8 JSON line: {"text": "..."}\n or {"error": "..."}\n
  Shutdown: {"cmd": "shutdown"}\n or EOF on stdin
"""
from __future__ import annotations

import io
import json
import os
import sys

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")


def main() -> None:
    import argparse

    import numpy as np
    import soundfile as sf
    from faster_whisper import WhisperModel
    from pydub import AudioSegment

    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="tiny")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    args = parser.parse_args()

    model = WhisperModel(args.model, device=args.device, compute_type=args.compute_type)
    sys.stderr.write("STT worker ready\n")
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
            audio_len = req.get("audio_len", 0)
            if audio_len <= 0:
                stdout.write((json.dumps({"error": "invalid audio_len"}) + "\n").encode())
                stdout.flush()
                continue

            audio_bytes = stdin.read(audio_len)
            audio = AudioSegment.from_file(io.BytesIO(audio_bytes))
            audio = audio.set_frame_rate(16000).set_channels(1)
            buf = io.BytesIO()
            audio.export(buf, format="wav")
            buf.seek(0)
            samples_np, _ = sf.read(buf)
            samples_np = samples_np.astype(np.float32)

            segments, _ = model.transcribe(
                samples_np,
                language="en",
                beam_size=1,
                best_of=5,
                temperature=0.0,
                condition_on_previous_text=False,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 400},
                hallucination_silence_threshold=2.0,
            )
            text = "".join(segment.text for segment in segments).strip()
            sys.stderr.write(f"[stt] ok len={len(text)} text={text[:80]!r}\n")
            sys.stderr.flush()
            stdout.write((json.dumps({"text": text}) + "\n").encode())
            stdout.flush()
        except Exception as exc:
            stdout.write((json.dumps({"error": str(exc)}) + "\n").encode())
            stdout.flush()


if __name__ == "__main__":
    main()
