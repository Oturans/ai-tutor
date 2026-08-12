from __future__ import annotations

import base64

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.dialog.manager import DialogManager
from app.llm.client import LLMError
from app.schemas import DialogTextRequest, DialogTextResponse, DialogVoiceResponse

router = APIRouter()


@router.post("/dialog/message", response_model=DialogTextResponse)
async def dialog_message(req: DialogTextRequest, request: Request) -> DialogTextResponse:
    dialog: DialogManager = request.app.state.dialog
    try:
        reply = await dialog.respond_text(req.session_id, req.text)
    except LLMError as exc:
        return JSONResponse(status_code=503, content={"detail": str(exc)})
    return DialogTextResponse(session_id=req.session_id, reply=reply)


@router.post("/dialog/voice", response_model=DialogVoiceResponse)
async def dialog_voice(request: Request) -> DialogVoiceResponse:
    form = await request.form()
    session_id = form.get("session_id")
    audio_file = form.get("audio")

    if not session_id or not audio_file:
        return JSONResponse(status_code=400, content={"detail": "session_id and audio are required"})

    audio_bytes = await audio_file.read()

    whisper = request.app.state.whisper
    tts = request.app.state.tts
    dialog: DialogManager = request.app.state.dialog

    user_transcript = await whisper.transcribe(audio_bytes)

    if not user_transcript.strip():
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
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    try:
        audio_data = await tts.synthesize(reply_text)
        audio_b64 = base64.b64encode(audio_data).decode("ascii")
    except Exception:
        audio_b64 = ""

    return DialogVoiceResponse(
        session_id=session_id,
        user_transcript=user_transcript,
        reply_text=reply_text,
        audio_base64=audio_b64,
    )