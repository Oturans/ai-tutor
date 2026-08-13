from __future__ import annotations

from app.catalog.topics import TOPICS, get_topic, get_topics


def test_catalog_has_24_topics() -> None:
    assert len(TOPICS) == 24


def test_catalog_has_expected_modes() -> None:
    modes = [t.mode for t in TOPICS]
    assert modes.count("free_talk") == 6
    assert modes.count("role_play") == 7
    assert modes.count("description") == 5
    assert modes.count("grammar") == 6


def test_catalog_character_matches_mode() -> None:
    for t in TOPICS:
        if t.mode in ("free_talk", "description"):
            assert t.character == "emma", f"{t.id}: {t.character} for {t.mode}"
        elif t.mode == "role_play":
            assert t.character == "tom", f"{t.id}: {t.character} for {t.mode}"
        elif t.mode == "grammar":
            assert t.character == "grace", f"{t.id}: {t.character} for {t.mode}"


def test_all_topics_have_unique_ids() -> None:
    ids = [t.id for t in TOPICS]
    assert len(ids) == len(set(ids)), "Duplicate topic IDs"


def test_all_topics_have_required_fields() -> None:
    for t in TOPICS:
        assert t.title_ru, f"{t.id} missing title_ru"
        assert t.title_en, f"{t.id} missing title_en"
        assert t.description_ru, f"{t.id} missing description_ru"
        assert t.character, f"{t.id} missing character"


def test_grammar_topics_have_target_grammar() -> None:
    for t in TOPICS:
        if t.mode == "grammar":
            assert t.target_grammar is not None, f"{t.id} grammar mode missing target_grammar"
        else:
            assert t.target_grammar is None, f"{t.id} non-grammar has target_grammar"


def test_get_topic_returns_topic_for_valid_id() -> None:
    topic = get_topic("ft_family")
    assert topic is not None
    assert topic.id == "ft_family"
    assert topic.character == "emma"


def test_get_topic_returns_none_for_unknown() -> None:
    assert get_topic("nonexistent") is None


def test_get_topics_filters_by_mode() -> None:
    free_talk = get_topics("free_talk")
    assert len(free_talk) == 6
    assert all(t.mode == "free_talk" for t in free_talk)

    role_play = get_topics("role_play")
    assert len(role_play) == 7

    grammar = get_topics("grammar")
    assert len(grammar) == 6
    assert all(t.target_grammar is not None for t in grammar)


def test_get_topics_no_filter_returns_all() -> None:
    all_topics = get_topics(None)
    assert len(all_topics) == 24
