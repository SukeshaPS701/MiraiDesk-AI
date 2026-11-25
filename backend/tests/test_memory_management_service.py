
import pytest

from app.services.memory_management_service import (
    detect_memory_management_intent,
)


# =========================================================
# UPDATE INTENT TESTS
# =========================================================

@pytest.mark.parametrize(
    ("message", "expected_type", "expected_content"),
    [
        (
            "Change my goal to become an AI researcher.",
            "goal",
            "become an AI researcher",
        ),
        (
            "Update my favorite programming language to Python.",
            "favorite_language",
            "Python",
        ),
        (
            "Set my location to Puttur.",
            "location",
            "Puttur",
        ),
        (
            "Replace my hometown with Bangalore.",
            "location",
            "Bangalore",
        ),
    ],
)
def test_detects_memory_update(
    message,
    expected_type,
    expected_content,
):
    result = detect_memory_management_intent(message)

    assert result is not None
    assert result["handled"] is True
    assert result["action"] == "update"
    assert result["status"] == "pending"
    assert result["memory_type"] == expected_type
    assert result["content"] == expected_content


def test_update_without_new_content_requires_clarification():
    result = detect_memory_management_intent(
        "Update my goal"
    )

    assert result["action"] == "update"
    assert result["status"] == "clarification_required"
    assert result["content"] is None


# =========================================================
# DELETE INTENT TESTS
# =========================================================

@pytest.mark.parametrize(
    ("message", "expected_type"),
    [
        ("Forget my location.", "location"),
        ("Delete my goal.", "goal"),
        (
            "Remove my favorite programming language.",
            "favorite_language",
        ),
    ],
)
def test_detects_memory_deletion(message, expected_type):
    result = detect_memory_management_intent(message)

    assert result is not None
    assert result["action"] == "delete"
    assert result["status"] == "pending"
    assert result["memory_type"] == expected_type


def test_delete_without_category_requires_clarification():
    result = detect_memory_management_intent(
        "Forget my saved information."
    )

    assert result["action"] == "delete"
    assert result["status"] == "clarification_required"
    assert result["memory_type"] is None


# =========================================================
# BULK DELETION PROTECTION
# =========================================================

@pytest.mark.parametrize(
    "message",
    [
        "Forget everything about me.",
        "Delete all my memories.",
        "Remove all my memories.",
        "Clear all my memories.",
    ],
)
def test_bulk_deletion_requires_confirmation(message):
    result = detect_memory_management_intent(message)

    assert result is not None
    assert result["action"] == "delete_all"
    assert result["status"] == "confirmation_required"
    assert result["requires_confirmation"] is True


# =========================================================
# UNRELATED MESSAGE TESTS
# =========================================================

@pytest.mark.parametrize(
    "message",
    [
        "Hello!",
        "Explain artificial intelligence.",
        "What is machine learning?",
        "What do you remember about me?",
        "",
    ],
)
def test_unrelated_messages_are_not_memory_commands(message):
    result = detect_memory_management_intent(message)

    assert result is None

from unittest.mock import Mock, patch

from app.services.memory_management_service import (
    process_memory_management,
)


# =========================================================
# MEMORY UPDATE EXECUTION TESTS
# =========================================================

@patch(
    "app.services.memory_management_service.update_memory"
)
@patch(
    "app.services.memory_management_service.get_relevant_memory"
)
def test_process_memory_management_updates_existing_memory(
    mock_get_memory,
    mock_update_memory,
):
    db = Mock()

    existing_memory = Mock(
        id=10,
        content="Become a developer",
    )

    updated_memory = Mock(
        id=10,
        content="Become an AI researcher",
    )

    mock_get_memory.return_value = existing_memory
    mock_update_memory.return_value = updated_memory

    result = process_memory_management(
        db=db,
        user_id=7,
        message="Change my goal to become an AI researcher.",
    )

    assert result["status"] == "success"
    assert result["action"] == "update"

    mock_get_memory.assert_called_once_with(
        db=db,
        user_id=7,
        memory_type="goal",
    )

    mock_update_memory.assert_called_once_with(
        db=db,
        memory_id=10,
        user_id=7,
        memory_type="goal",
        content="become an AI researcher",
    )


# =========================================================
# MEMORY DELETE EXECUTION TESTS
# =========================================================

@patch(
    "app.services.memory_management_service.delete_memory"
)
@patch(
    "app.services.memory_management_service.get_relevant_memory"
)
def test_process_memory_management_deletes_existing_memory(
    mock_get_memory,
    mock_delete_memory,
):
    db = Mock()

    existing_memory = Mock(id=15)

    mock_get_memory.return_value = existing_memory
    mock_delete_memory.return_value = existing_memory

    result = process_memory_management(
        db=db,
        user_id=7,
        message="Forget my location.",
    )

    assert result["status"] == "success"
    assert result["action"] == "delete"

    mock_delete_memory.assert_called_once_with(
        db=db,
        memory_id=15,
        user_id=7,
    )


# =========================================================
# MISSING MEMORY TESTS
# =========================================================

@patch(
    "app.services.memory_management_service.get_relevant_memory"
)
def test_update_returns_not_found_when_memory_is_missing(
    mock_get_memory,
):
    db = Mock()
    mock_get_memory.return_value = None

    result = process_memory_management(
        db=db,
        user_id=7,
        message="Change my goal to become an AI researcher.",
    )

    assert result["status"] == "not_found"
    assert result["action"] == "update"


@patch(
    "app.services.memory_management_service.get_relevant_memory"
)
def test_delete_returns_not_found_when_memory_is_missing(
    mock_get_memory,
):
    db = Mock()
    mock_get_memory.return_value = None

    result = process_memory_management(
        db=db,
        user_id=7,
        message="Forget my location.",
    )

    assert result["status"] == "not_found"
    assert result["action"] == "delete"


# =========================================================
# BULK DELETE SAFETY TEST
# =========================================================

@patch(
    "app.services.memory_management_service.get_relevant_memory"
)
def test_bulk_delete_never_executes_automatically(
    mock_get_memory,
):
    db = Mock()

    result = process_memory_management(
        db=db,
        user_id=7,
        message="Delete all my memories.",
    )

    assert result["status"] == "confirmation_required"
    assert result["action"] == "delete_all"

    mock_get_memory.assert_not_called()

