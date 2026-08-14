from __future__ import annotations

import logging
import logging.config
import os
from contextlib import asynccontextmanager

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.db.database import init_db
from app.dialog.manager import DialogManager
from app.evaluator.evaluator import Evaluator
from app.llm.client import OllamaClient
from app.routers import catalog, dialog, health, sessions, stats
from app.stt.transcriber import WhisperTranscriber
from app.tts.say_synth import SaySynthesizer
from app.tts.synth import TTSSynthesizer


def _setup_logging() -> None:
    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "standard": {
                "format": "%(asctime)s %(levelname)-8s %(name)-20s: %(message)s",
                "datefmt": "%H:%M:%S",
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "standard",
                "level": "INFO",
            },
            "file": {
                "class": "logging.FileHandler",
                "filename": "/tmp/ai-tutor-app.log",
                "formatter": "standard",
                "level": "INFO",
                "mode": "a",
            },
        },
        "loggers": {
            "ai-tutor": {
                "level": "INFO",
                "handlers": ["console", "file"],
                "propagate": True,
            },
        },
        "root": {
            "level": "INFO",
            "handlers": ["console", "file"],
        },
    })


logger = logging.getLogger("ai-tutor.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    _setup_logging()
    init_db()
    app.state.llm = OllamaClient(
        base_url=settings.ollama_base_url,
        api_key=settings.ollama_api_key,
        model=settings.ollama_model,
        timeout=settings.llm_timeout,
    )
    app.state.dialog = DialogManager(llm=app.state.llm)
    app.state.evaluator = Evaluator(llm=app.state.llm)
    app.state.whisper = WhisperTranscriber(
        model_name=settings.whisper_model,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
        timeout=settings.stt_timeout,
    )
    if settings.tts_engine == "say":
        app.state.tts = SaySynthesizer(voice=settings.say_voice)
    else:
        app.state.tts = TTSSynthesizer(
            language=settings.tts_language,
            speaker=settings.tts_speaker,
            timeout=settings.tts_timeout,
        )

    if settings.preload_workers:
        try:
            await app.state.whisper._ensure_worker()
            await app.state.tts._ensure_worker()
            logger.info("STT/TTS workers preloaded")
        except Exception as exc:
            logger.warning("Failed to preload STT/TTS workers: %s", exc)

    yield
    await app.state.whisper.stop()
    await app.state.tts.stop()
    await app.state.llm.close()


app = FastAPI(title="AI English Tutor", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api")
app.include_router(catalog.router, prefix="/api")
app.include_router(dialog.router, prefix="/api")
app.include_router(sessions.router, prefix="/api")
app.include_router(stats.router, prefix="/api")
