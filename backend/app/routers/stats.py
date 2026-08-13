from __future__ import annotations

import json

from fastapi import APIRouter
from sqlmodel import select

from app.db.database import get_db_session
from app.db.models import Session as DBSession
from app.schemas import ProgressPoint, RadarScoresSchema, StatsSummary

router = APIRouter()


def _parse_radar(radar_json: str | None) -> RadarScoresSchema | None:
    if not radar_json:
        return None
    try:
        data = json.loads(radar_json)
        return RadarScoresSchema.model_validate(data)
    except (json.JSONDecodeError, TypeError, ValueError):
        return None


def _overall_score(radar_json: str | None) -> int | None:
    radar = _parse_radar(radar_json)
    if radar is None:
        return None
    return round((radar.vocabulary + radar.grammar + radar.fluency + radar.comprehension) / 4)


@router.get("/stats/summary", response_model=StatsSummary)
async def get_stats_summary() -> StatsSummary:
    with get_db_session() as db:
        sessions = db.exec(
            select(DBSession).order_by(DBSession.created_at.desc())
        ).all()

        total_sessions = len(sessions)
        total_minutes = sum(s.duration_sec for s in sessions) // 60

        completed = [s for s in sessions if s.radar_json]
        avg_overall = None
        avg_duration_sec = None
        avg_radar = None
        progress: list[ProgressPoint] = []

        if completed:
            overalls = [_overall_score(s.radar_json) for s in completed]
            overalls = [o for o in overalls if o is not None]
            if overalls:
                avg_overall = round(sum(overalls) / len(overalls))
                progress = [
                    ProgressPoint(date=s.created_at, overall=o)
                    for s, o in zip(completed, overalls)
                    if o is not None
                ]
                progress.reverse()

            durations = [s.duration_sec for s in completed if s.duration_sec]
            if durations:
                avg_duration_sec = round(sum(durations) / len(durations))

            radar_sum = {"vocabulary": 0, "grammar": 0, "fluency": 0, "comprehension": 0}
            radar_count = 0
            for s in completed:
                radar = _parse_radar(s.radar_json)
                if radar is None:
                    continue
                radar_sum["vocabulary"] += radar.vocabulary
                radar_sum["grammar"] += radar.grammar
                radar_sum["fluency"] += radar.fluency
                radar_sum["comprehension"] += radar.comprehension
                radar_count += 1
            if radar_count > 0:
                avg_radar = RadarScoresSchema(
                    vocabulary=radar_sum["vocabulary"] // radar_count,
                    grammar=radar_sum["grammar"] // radar_count,
                    fluency=radar_sum["fluency"] // radar_count,
                    comprehension=radar_sum["comprehension"] // radar_count,
                )

        last_session_at = max(
            (s.created_at for s in sessions if s.created_at), default=None
        )

        return StatsSummary(
            total_sessions=total_sessions,
            total_minutes=total_minutes,
            avg_overall=avg_overall,
            avg_duration_sec=avg_duration_sec,
            last_session_at=last_session_at,
            avg_radar=avg_radar,
            progress=progress,
        )
