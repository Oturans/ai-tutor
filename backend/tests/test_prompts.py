from __future__ import annotations

from app.llm.prompts import WRAP_UP_INSTRUCTION, build_system_prompt


def test_emma_free_talk_prompt() -> None:
    prompt = build_system_prompt("emma", "free_talk", "My family")
    assert "Emma" in prompt
    assert "friendly" in prompt
    assert "My family" in prompt
    assert "A1-A2" in prompt
    assert "follow-up questions" in prompt
    assert "English" in prompt


def test_tom_role_play_prompt() -> None:
    prompt = build_system_prompt("tom", "role_play", "Café")
    assert "Tom" in prompt
    assert "casual" in prompt
    assert "Café" in prompt
    assert "Stay in character" in prompt
    assert "Guide the situation" in prompt


def test_grace_grammar_prompt() -> None:
    prompt = build_system_prompt("grace", "grammar", "Past Simple", "Past Simple")
    assert "Grace" in prompt
    assert "grammar coach" in prompt
    assert "Past Simple" in prompt
    assert "Focus the conversation on Past Simple" in prompt
    assert "Praise correct usage" in prompt


def test_description_prompt_uses_follow_up() -> None:
    prompt = build_system_prompt("emma", "description", "My day")
    assert "describe the topic" in prompt
    assert "who, what, where, when, why" in prompt


def test_all_prompts_have_common_rules() -> None:
    for char in ["emma", "tom", "grace"]:
        for mode in ["free_talk", "role_play", "description", "grammar"]:
            grammar = "Present Simple" if mode == "grammar" else None
            prompt = build_system_prompt(char, mode, "Test topic", grammar)
            assert "A1-A2" in prompt, f"{char}/{mode} missing A1-A2"
            assert "1-3 sentences" in prompt, f"{char}/{mode} missing length rule"
            assert "Do NOT use Russian" in prompt, f"{char}/{mode} missing no-russian"
            assert "Do NOT use markdown" in prompt, f"{char}/{mode} missing no-markdown"
            assert "echo the correct version" in prompt, f"{char}/{mode} missing echo rule"


def test_wrap_up_instruction_exists() -> None:
    assert "ending soon" in WRAP_UP_INSTRUCTION
    assert "goodbye" in WRAP_UP_INSTRUCTION.lower()
