from __future__ import annotations

import base64
import logging
import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.dialog.manager import DialogManager
from app.llm.client import LLMError
from app.schemas import DialogTextRequest, DialogTextResponse, DialogVoiceResponse

router = APIRouter()
logger = logging.getLogger("ai-tutor.dialog")


@router.post("/dialog/message", response_model=DialogTextResponse)
async def dialog_message(req: DialogTextRequest, request: Request) -> DialogTextResponse:
    dialog: DialogManager = request.app.state.dialog
    t0 = time.monotonic()
    try:
        reply = await dialog.respond_text(req.session_id, req.text)
    except LLMError as exc:
        logger.warning("[text] LLM error: %s", exc)
        return JSONResponse(status_code=503, content={"detail": str(exc)})
    elapsed = (time.monotonic() - t0) * 1000
    logger.info("[text] session=%s llm=%.0fms reply=%r", req.session_id[:8], elapsed, reply[:80])
    return DialogTextResponse(session_id=req.session_id, reply=reply)


@router.post("/dialog/voice", response_model=DialogVoiceResponse)
async def dialog_voice(request: Request) -> DialogVoiceResponse:
    t_start = time.monotonic()

    form = await request.form()
    session_id = form.get("session_id")
    audio_file = form.get("audio")

    if not session_id or not audio_file:
        return JSONResponse(status_code=400, content={"detail": "session_id and audio are required"})

    audio_bytes = await audio_file.read()
    t_form = time.monotonic()

    whisper = request.app.state.whisper
    tts = request.app.state.tts
    dialog: DialogManager = request.app.state.dialog

    user_transcript = await whisper.transcribe(audio_bytes)
    t_stt = time.monotonic()

    if not user_transcript.strip():
        logger.info("[voice] session=%s stt=%.0fms EMPTY — no speech detected",
                     session_id[:8], (t_stt - t_form) * 1000)
        return DialogVoiceResponse(
            session_id=session_id,
            user_transcript="",
            reply_text="",
            audio_base64="",
            error="Could not recognize speech. Please try again.",
        )

    try:
        reply_text = await dialog.respond_text(session_id, user_transcript)
    except LLMError as exc:
        logger.warning("[voice] session=%s LLM error: %s", session_id[:8], exc)
        return JSONResponse(status_code=503, content={"detail": str(exc)})
    t_llm = time.monotonic()

    try:
        audio_data = await tts.synthesize(reply_text)
        audio_b64 = base64.b64encode(audio_data).decode("ascii")
    except Exception:
        audio_b64 = ""
    t_tts = time.monotonic()

    total = (t_tts - t_start) * 1000
    logger.info(
        "[voice] session=%s form=%.0fms stt=%.0fms llm=%.0fms tts=%.0fms total=%.0fms "
        "transcript=%r reply=%r audio=%dKB",
        session_id[:8],
        (t_form - t_start) * 1000,
        (t_stt - t_form) * 1000,
        (t_llm - t_stt) * 1000,
        (t_tts - t_llm) * 1000,
        total,
        user_transcript[:50],
        reply_text[:50],
        len(audio_b64) // 1024 if audio_b64 else 0,
    )

    return DialogVoiceResponse(
        session_id=session_id,
        user_transcript=user_transcript,
        reply_text=reply_text,
        audio_base64=audio_b64,
    )