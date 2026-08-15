from __future__ import annotations

import base64
import json
import logging
import time
from dataclasses import asdict

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.catalog.topics import get_topic
from app.config import settings
from app.dialog.manager import DialogManager, SessionNotFoundError
from app.llm.client import LLMError
from app.schemas import (
    DialogTextRequest,
    DialogTextResponse,
    DialogVoiceResponse,
    EndSessionRequest,
    ErrorSchema,
    EvaluationResultSchema,
    NewWordSchema,
    RadarScoresSchema,
    StartSessionRequest,
    StartSessionResponse,
    TopicSchema,
    WrapUpResponse,
)

router = APIRouter()
logger = logging.getLogger("ai-tutor.dialog")


def _perf(event: str, **fields) -> None:
    if not settings.perf_log_enabled:
        return
    record = {"event": event, "t": time.monotonic(), **fields}
    with open("/tmp/ai-tutor-perf.jsonl", "a") as f:
        f.write(json.dumps(record, default=str) + "\n")


@router.post("/dialog/start", response_model=StartSessionResponse)
async def dialog_start(req: StartSessionRequest, request: Request) -> StartSessionResponse:
    topic = get_topic(req.topic_id)
    if topic is None:
        return JSONResponse(status_code=404, content={"detail": f"Topic not found: {req.topic_id}"})

    dialog: DialogManager = request.app.state.dialog
    t0 = time.monotonic()
    try:
        session_id, starter = await dialog.start_session(req.topic_id, req.session_id)
    except LLMError as exc:
        logger.warning("[start] LLM error: %s", exc)
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    elapsed = (time.monotonic() - t0) * 1000
    logger.info("[start] session=%s topic=%s llm=%.0fms starter=%r",
                session_id[:8], req.topic_id, elapsed, starter[:80])

    return StartSessionResponse(
        session_id=session_id,
        starter=starter,
        topic=TopicSchema(**asdict(topic)),
    )


@router.post("/dialog/message", response_model=DialogTextResponse)
async def dialog_message(req: DialogTextRequest, request: Request) -> DialogTextResponse:
    dialog: DialogManager = request.app.state.dialog
    t0 = time.monotonic()
    try:
        reply = await dialog.respond_text(req.session_id, req.text)
    except SessionNotFoundError:
        return JSONResponse(status_code=404, content={"detail": "Session not found"})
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
    _perf("voice_audio", session_id=session_id, audio_bytes=len(audio_bytes))
    if len(audio_bytes) > settings.max_audio_size:
        return JSONResponse(
            status_code=413,
            content={"detail": f"Audio file too large: {len(audio_bytes)} bytes (max {settings.max_audio_size})"},
        )

    t_form = time.monotonic()

    whisper = request.app.state.whisper
    tts = request.app.state.tts
    dialog: DialogManager = request.app.state.dialog

    user_transcript = await whisper.transcribe(audio_bytes)
    t_stt = time.monotonic()
    _perf("voice_stt", session_id=session_id, transcript=user_transcript, stt_ms=(t_stt - t_form) * 1000)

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
    except SessionNotFoundError:
        return JSONResponse(status_code=404, content={"detail": "Session not found"})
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
    _perf("voice_done",
          session_id=session_id,
          form_ms=(t_form - t_start) * 1000,
          stt_ms=(t_stt - t_form) * 1000,
          llm_ms=(t_llm - t_stt) * 1000,
          tts_ms=(t_tts - t_llm) * 1000,
          total_ms=total,
          transcript=user_transcript,
          reply=reply_text,
          audio_kb=len(audio_b64) // 1024 if audio_b64 else 0)
    logger.info("[voice] session=%s total=%.0fms transcript=%r", session_id[:8], total, user_transcript[:50])

    return DialogVoiceResponse(
        session_id=session_id,
        user_transcript=user_transcript,
        reply_text=reply_text,
        audio_base64=audio_b64,
    )


@router.post("/dialog/wrap-up", response_model=WrapUpResponse)
async def dialog_wrap_up(request: Request) -> WrapUpResponse:
    form = await request.form()
    session_id = form.get("session_id")
    if not session_id:
        return JSONResponse(status_code=400, content={"detail": "session_id is required"})

    dialog: DialogManager = request.app.state.dialog
    try:
        reply = await dialog.wrap_up(session_id)
    except SessionNotFoundError:
        return JSONResponse(status_code=404, content={"detail": "Session not found"})
    except LLMError as exc:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    return WrapUpResponse(session_id=session_id, reply=reply)


@router.post("/dialog/end", response_model=EvaluationResultSchema)
async def dialog_end(req: EndSessionRequest, request: Request) -> EvaluationResultSchema:
    dialog: DialogManager = request.app.state.dialog
    evaluator = request.app.state.evaluator
    t0 = time.monotonic()
    try:
        result = await dialog.end_session(req.session_id, evaluator)
    except SessionNotFoundError:
        return JSONResponse(status_code=404, content={"detail": "Session not found"})
    except LLMError as exc:
        logger.warning("[end] LLM error: %s", exc)
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    elapsed = (time.monotonic() - t0) * 1000
    logger.info("[end] session=%s eval=%.0fms radar=%s errors=%d words=%d",
                req.session_id[:8], elapsed, result.radar.model_dump(),
                len(result.errors), len(result.new_words))

    return EvaluationResultSchema(
        radar=RadarScoresSchema(**result.radar.model_dump()),
        errors=[ErrorSchema(**e.model_dump()) for e in result.errors],
        new_words=[NewWordSchema(**w.model_dump()) for w in result.new_words],
        comment=result.comment,
    )
