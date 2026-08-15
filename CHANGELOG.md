# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- `LICENSE` (MIT).
- `CONTRIBUTING.md`.
- `docs/architecture.md`.
- Moved internal planning docs to `docs/planning/`.
- Translated all documentation to English.

## [0.1.0] - 2026-08-15

### Added
- Voice performance tracing, toggleable via `PERF_LOG_ENABLED` (writes to
  `/tmp/ai-tutor-perf.jsonl`).
- `_get_env_bool` helper for boolean environment variables.

### Changed
- Default TTS voice switched to `Karen` (`SAY_VOICE`).
- faster-whisper optimizations: `beam_size=1`, VAD filter, `temperature=0`.
- STT worker stderr forwarded to `/tmp/ai-tutor-stt-worker.log`.

### Fixed
- Backend health polling up to 60s during startup.

## [0.0.1] - 2026-08-12

### Added
- MVP: text and voice dialogue with a virtual teacher (Emma).
- Topic catalog with 4 modes and 3 characters.
- Post-session assessment (radar, errors, new words).
- Session history and statistics.
- Docker compose stack and CI workflow.
