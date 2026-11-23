
from unittest.mock import Mock

import pytest

from app.models.memory import Memory
from app.services.memory_service import (
    extract_memory_from_message,
    get_memory_type_from_message,
    get_relevant_memories,
    is_memory_question,
)


# =========================================================
# MEMORY EXTRACTION TESTS
# =========================================================

@pytest.mark.parametrize(
    ("message", "memory_type", "expected"),
    [
        (
            "My favorite programming language is Python. I enjoy gaming.",
            "favorite_language",
            "Python",
        ),
        (
            "My goal is to become an AI engineer. I love anime.",
            "goal",
            "to become an AI engineer",
        ),
        (
            "I live in Puttur. I study computer science.",
            "location",
            "Puttur",
        ),
    ],
)
def test_extract_memory_stops_at_first_sentence(
    message: str,
    memory_type: str,
    expected: str,
):
    """Only the relevant first sentence should be extracted."""

    result = extract_memory_from_message(message, memory_type)

    assert result == expected


def test_extract_memory_returns_none_for_empty_message():
    assert extract_memory_from_message("", "goal") is None


def test_extract_memory_returns_none_for_unknown_memory_type():
    result = extract_memory_from_message(
        "My favorite color is blue.",
        "favorite_color",
    )

    assert result is None


# =========================================================
# MEMORY TYPE DETECTION TESTS
# =========================================================

@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("My favorite programming language is Python.", "favorite_language"),
        ("My goal is to become an AI engineer.", "goal"),
        ("I live in Puttur.", "location"),
        ("Explain machine learning.", None),
    ],
)
def test_get_memory_type_from_message(message, expected):
    assert get_memory_type_from_message(message) == expected


# =========================================================
# MEMORY QUESTION DETECTION TESTS
# =========================================================

@pytest.mark.parametrize(
    "message",
    [
        "What is my goal?",
        "What is my favorite programming language?",
        "Where do I live?",
        "What do you remember about me?",
        "What do you know about me?",
        "Show my saved memories.",
        "List my memories.",
    ],
)
def test_is_memory_question_recognizes_memory_questions(message):
    assert is_memory_question(message) is True


@pytest.mark.parametrize(
    "message",
    [
        "Explain artificial intelligence.",
        "Write a Python program.",
        "What is machine learning?",
        "",
    ],
)
def test_is_memory_question_rejects_unrelated_questions(message):
    assert is_memory_question(message) is False


# =========================================================
# MULTI-MEMORY RETRIEVAL TESTS
# =========================================================

def test_get_relevant_memories_returns_multiple_user_memories():
    """Multiple memories should be retrieved for the requested user."""

    db = Mock()

    expected_memories = [
        Mock(memory_type="goal", content="Become an AI engineer"),
        Mock(memory_type="favorite_language", content="Python"),
        Mock(memory_type="location", content="Puttur"),
    ]

    query = db.query.return_value
    query.filter.return_value = query
    query.order_by.return_value = query
    query.limit.return_value = query
    query.all.return_value = expected_memories

    result = get_relevant_memories(
        db=db,
        user_id=7,
        limit=5,
    )

    assert result == expected_memories
    db.query.assert_called_once_with(Memory)
    query.limit.assert_called_once_with(5)
    query.all.assert_called_once()


def test_get_relevant_memories_filters_by_memory_type():
    """Category-specific retrieval should apply the requested type."""

    db = Mock()

    query = db.query.return_value
    query.filter.return_value = query
    query.order_by.return_value = query
    query.limit.return_value = query
    query.all.return_value = []

    get_relevant_memories(
        db=db,
        user_id=7,
        memory_type="goal",
        limit=3,
    )

    assert query.filter.call_count == 2
    query.limit.assert_called_once_with(3)


def test_get_relevant_memories_returns_empty_for_non_positive_limit():
    """Invalid limits should not trigger a database query."""

    db = Mock()

    result = get_relevant_memories(
        db=db,
        user_id=7,
        limit=0,
    )

    assert result == []
    db.query.assert_not_called()


def test_get_relevant_memories_enforces_user_isolation():
    """The retrieval query must filter by the requested user ID."""

    db = Mock()

    query = db.query.return_value
    query.filter.return_value = query
    query.order_by.return_value = query
    query.limit.return_value = query
    query.all.return_value = []

    get_relevant_memories(
        db=db,
        user_id=42,
        limit=5,
    )

    # The first database filter must include the requested user's ID.
    first_filter = query.filter.call_args_list[0]

    assert len(first_filter.args) == 1
    assert first_filter.args[0].compare(Memory.user_id == 42)
