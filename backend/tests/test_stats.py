from __future__ import annotations

from app.routers.stats import _overall_score, _parse_radar
from app.schemas import RadarScoresSchema

# --- _parse_radar ---

def test_parse_radar_valid_json() -> None:
    radar = _parse_radar('{"vocabulary": 60, "grammar": 50, "fluency": 70, "comprehension": 80}')
    assert isinstance(radar, RadarScoresSchema)
    assert radar.vocabulary == 60
    assert radar.grammar == 50
    assert radar.fluency == 70
    assert radar.comprehension == 80


def test_parse_radar_none() -> None:
    assert _parse_radar(None) is None


def test_parse_radar_empty() -> None:
    assert _parse_radar("") is None


def test_parse_radar_invalid_json() -> None:
    assert _parse_radar("not-json") is None


def test_parse_radar_missing_keys() -> None:
    assert _parse_radar('{"vocabulary": 60}') is None


# --- _overall_score ---

def test_overall_score_valid() -> None:
    score = _overall_score('{"vocabulary": 60, "grammar": 50, "fluency": 70, "comprehension": 80}')
    assert score == 65


def test_overall_score_none() -> None:
    assert _overall_score(None) is None


def test_overall_score_invalid() -> None:
    assert _overall_score("not-json") is None
