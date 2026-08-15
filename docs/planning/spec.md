# AI English Tutor — MVP specification

## 1. Idea

A web application for developing conversational English skills for beginners
(A1–A2). The user talks to a virtual teacher by voice or text in short
3–5 minute sessions, choosing a topic from a catalog. After the session they
receive a skill assessment (radar) and a list of errors/new words.

## 2. Goals and non-goals

**Goals:**
- Develop conversational skills at A1–A2.
- A simple, locally runnable web application.
- Voice and text interaction.
- Gentle error correction + post-session review.

**Non-goals (for now):**
- Monetization.
- Mobile app / Telegram bot (consider later).
- Gamification (badges, levels) — for now only statistics + assessment.

## 3. Audience

- Level: **A1–A2**.
- Interface and learner hints — **in Russian**.
- Dialogues and teacher replies — **in English**.

## 4. Platform

- Web application, runs locally.
- Later — Telegram bot and/or mobile app as separate frontends to the same
  backend.

## 5. Interaction format

- **Voice mode**: user speaks into the microphone → local STT → text → LLM
  (cloud) → reply text → local TTS → sound.
- **Text mode**: chat like a messenger.
- Switched by the user at any time.
- The dialogue transcript is always visible on screen.

## 6. Local / cloud split

| Component | Where | What it uses |
|-----------|-------|--------------|
| STT (speech recognition) | local | Whisper (tiny/base for speed) |
| TTS (voice synthesis) | local | Silero TTS or Piper TTS |
| LLM (dialogue, assessment) | cloud | ollama cloud (from provided models) |

Rationale: STT/TTS locally — minimal latency for recording/voice synthesis and
works without external APIs. LLM in the cloud — dialogue and assessment quality
is higher than local small models; replies are short, latency is acceptable.

> Optional for the future: a small local LLM for fast "stubs" (greeting,
> acknowledgment) while the cloud model generates the main reply. Not included
> in the MVP.

## 7. Modes (MVP)

All 4 modes are selected by the user from the catalog:

### 7.1 Free talk on a topic
- The user picks a topic from the catalog (e.g. "My family", "Food I like",
  "My day").
- The teacher leads a free conversation within the topic, adapting difficulty
  to A1–A2.

### 7.2 Role-play situations
- Catalog of situations: café, airport, shop, doctor, hotel, directions, bank.
- The teacher plays the role of the interlocutor (waiter, guide, doctor, etc.).
- The learner plays themselves. Goal: complete an everyday situation.

### 7.3 Description / everyday life
- Short tasks: "Tell me about your day", "Describe your room",
  "What did you do yesterday?".
- The teacher asks guiding questions, helps expand the topic.

### 7.4 Grammar training
- The user picks a grammar topic (Present Simple, Past Simple, there is/are,
  can/can't, etc.).
- The teacher builds the dialogue so the learner practices that specific
  structure: asks questions, prompts use of the form.

## 8. Topic catalog

A single catalog for all modes. Each entry:
- `id`, `mode`, `title (RU)`, `title (EN)`, `short description (RU)`,
  `teacher starter reply (EN)`, `optional: target grammar / vocabulary`.

Initial set (extensible):
- Free talk: My family, My job/studies, Food I like, My home, My hobbies,
  Weather & seasons.
- Role-play: Café, Airport, Hotel, Shop, Doctor, Directions, Bank.
- Description: My day, My room, Last weekend, My best friend, My city.
- Grammar: Present Simple, Past Simple, there is/are, can/can't,
  comparatives, going to / will.

## 9. Teacher characters

Several characters, each tuned to a class of modes:

| Character | Modes | Style |
|-----------|-------|-------|
| **Emma** — friendly mentor | Free talk, Description | soft, lots of support, speaks slowly, repeats |
| **Tom** — situation partner | Role-play | plays roles, keeps the scenario, politely redirects |
| **Grace** — grammar coach | Grammar | methodically guides to the target structure, praises correct usage |

All characters:
- Speak English, adapt vocabulary to A1–A2.
- Short replies (1–3 sentences) so the learner can answer easily.
- Support, do not criticize in the moment (see Correction).

> In the future, a choice of voice/accent could be offered. In the MVP — a
> fixed voice per character.

## 10. Error correction (hybrid)

- **In the moment**: only correct critical errors — those that break meaning
  or are completely unclear. The teacher repeats the learner's phrase in the
  correct form naturally (not a "correction", but an echo):
  > Learner: "I go to school yesterday."
  > Emma: "Oh, you went to school yesterday! What did you do there?"
- **At the end of the session**: a summary with all collected errors, grouped
  by type (grammar, vocabulary, word order, pronunciation — only if voice was
  used), plus a list of new words the learner learned/encountered.

## 11. Progress assessment — skill radar

After each session — a results screen:

**Radar (percentages 0–100 per category):**
- **Vocabulary** — variety and appropriateness of words.
- **Grammar** — correctness of structures.
- **Fluency** — length of replies, pace, absence of long pauses (by voice —
  STT timings; by text — length and coherence).
- **Comprehension** — how well the learner's replies match the teacher's
  questions.

**Additionally below the radar:**
- List of errors (with the correct version and explanation in Russian).
- List of new words from the session.
- A short teacher comment (1–2 sentences in Russian).

**Cumulative statistics (on the home page):**
- Number of sessions, total time.
- Radar dynamics by week (simple chart).
- History of recent sessions (can return and view the dialogue).

## 12. Session duration

- Target: **3–5 minutes**.
- The app gently suggests ending the conversation after ~4 minutes
  (teacher: "Great! Let's wrap up. Any last words?").
- The user can end earlier with the "End session" button.
- No hard cutoff timer.

## 13. Architecture (conceptual)

```
Browser (UI)
  │  sound/text
  ▼
Backend (local, Python/FastAPI)
  ├── STT: Whisper (local, faster-whisper)
  ├── TTS: Silero/Piper (local)
  ├── Dialog manager ──> LLM: ollama cloud (REST)
  ├── Evaluator ──> LLM: ollama cloud (REST) — review and radar
  └── Storage: SQLite (session history, errors, statistics)
```

Voice reply flow:
1. Browser records audio (MediaRecorder) → sends to backend.
2. Backend: Whisper → text.
3. Dialog manager: system prompt (character + mode + topic + history)
   + learner text → ollama cloud → teacher reply.
4. TTS (Silero/Piper) → audio → browser (audio + reply text).

Text reply flow: steps 3–4 (without 1, 2; no voice synthesis by default,
voice synthesis optional).

Assessment: at session end the Dialog manager sends the full history to the
Evaluator (a separate prompt on ollama cloud) → radar + errors + new words →
saved to SQLite and shown on the results screen.

## 14. Data and storage

SQLite, tables (minimal):
- `sessions` — id, date, mode, topic, character, duration, radar (JSON).
- `messages` — id, session_id, role (teacher/student), text, ts.
- `errors` — id, session_id, type, original, correction, note.
- `new_words` — id, session_id, word, translation.

## 15. UI — screens (minimum)

1. **Home**: topic/mode catalog (cards), statistics, history.
2. **Session**: implicit character selection (by mode), mode indicator,
   voice/text toggle, record button, chat transcript, timer, "End".
3. **Results**: radar, errors, new words, comment, "repeat" / "home".
4. **History**: list of past sessions, open → view dialogue and assessment.

## 16. Stack (proposed, finalized during implementation)

- Backend: **Python 3.11+, FastAPI**, uvicorn.
- STT: **faster-whisper** (CTranslate2, tiny or base model).
- TTS: **Silero TTS** (en, single-speaker) or **Piper** (en_US, low latency).
- LLM: **ollama cloud** — the specific model will be chosen from the provided
  list during implementation (criteria: dialogue quality at A1–A2, system
  prompt support, speed).
- Storage: **SQLite** (sqlmodel or sqlite3).
- Frontend: minimal — vanilla + WebSocket for streaming, or Vite + React if
  reactivity is wanted. Decided during implementation.

## 17. MVP boundaries (what we do not do in the first version)

- No mobile app / Telegram bot.
- No gamification (badges, streaks, levels).
- No voice/accent choice — a fixed voice per character.
- No individual adaptive plan — the user chooses themselves.
- No pronunciation checking (only STT recognition, not accent assessment).
- No multi-user / accounts — a local app for a single user.

## 18. Open questions (for implementation)

- Which specific ollama cloud model to use for dialogue and for assessment
  (one or different)?
- faster-whisper: tiny vs base — measure latency on the target hardware.
- Piper vs Silero: measure en-voice quality and latency.
- Frontend: vanilla vs React — decide based on effort for the results UI
  (radar).
- Audio format between browser and backend (webm/opus → wav on the backend).
