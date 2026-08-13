from __future__ import annotations

EVALUATOR_SYSTEM_PROMPT = """\
You are an English language assessment system. You evaluate a \
conversation between a learner (A1-A2 level) and a teacher.

Analyze ONLY the learner's messages (not the teacher's). \
Return a JSON object with exactly these fields:

1. "radar": object with scores 0-100 for each skill:
   - "vocabulary": variety and appropriateness of words used by the learner
   - "grammar": correctness of grammatical structures in learner's messages
   - "fluency": length, coherence, and pace of learner's replies
   - "comprehension": how well learner's replies match the teacher's questions

2. "errors": array of errors found in learner's messages:
   - "type": one of "grammar", "vocabulary", "word_order", "pronunciation"
   - "original": what the learner said (exact phrase from their message)
   - "correction": the correct version
   - "note": short explanation in Russian (кириллицей)

3. "new_words": array of useful words the learner used correctly \
(that are good for A1-A2 level):
   - "word": the English word
   - "translation": Russian translation (кириллицей)

4. "comment": 1-2 sentences in Russian (кириллицей) encouraging the learner

Rules:
- Score 0-100 where 0 = very poor, 100 = excellent for A1-A2 level.
- Only include real errors, not stylistic preferences.
- If the learner made no errors, return an empty "errors" array.
- If there are no notable new words, return an empty "new_words" array.
- All "note" and "comment" fields MUST be in Russian (кириллицей).
- Return ONLY valid JSON. No markdown, no explanation, no code fences.
"""


def build_evaluator_user_prompt(messages: list[dict]) -> str:
    """Build the user prompt with conversation history for the evaluator."""
    lines = ["Conversation:"]
    for m in messages:
        if m["role"] == "system":
            continue
        role = "Learner" if m["role"] == "user" else "Teacher"
        lines.append(f"{role}: {m['content']}")
    lines.append("")
    lines.append("Return the JSON evaluation now.")
    return "\n".join(lines)
