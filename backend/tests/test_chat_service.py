
from unittest.mock import Mock

import pytest

from app.ai.service import AIServiceError
from app.services import chat_service as chat_module
from app.services.chat_service import ChatService


def test_ai_failure_does_not_save_chat_messages(
    monkeypatch: pytest.MonkeyPatch,
):
    """AI failure must occur before either chat message is saved."""

    db = Mock()

    monkeypatch.setattr(
        chat_module,
        "get_conversation",
        Mock(return_value=Mock()),
    )

    monkeypatch.setattr(
        chat_module,
        "get_conversation_messages",
        Mock(return_value=[]),
    )

    monkeypatch.setattr(
        chat_module,
        "is_memory_question",
        Mock(return_value=False),
    )

    monkeypatch.setattr(
        chat_module,
        "process_memory",
        Mock(return_value=None),
    )

    # Keep this unit test isolated from the real database/memory layer.
    monkeypatch.setattr(
        chat_module,
        "get_relevant_memories",
        Mock(return_value=[]),
    )

    service = ChatService()

    monkeypatch.setattr(
        service.ai_service,
        "generate_response",
        Mock(
            side_effect=AIServiceError(
                "Controlled test failure",
                status_code=503,
            )
        ),
    )

    add_message_mock = Mock()

    monkeypatch.setattr(
        chat_module,
        "add_message",
        add_message_mock,
    )

    with pytest.raises(AIServiceError) as error:
        service.chat(
            db=db,
            conversation_id=13,
            user_id=2,
            message="Explain quantum computing.",
        )

    assert error.value.status_code == 503
    add_message_mock.assert_not_called()
    db.commit.assert_not_called()


def test_successful_chat_saves_both_messages(
    monkeypatch: pytest.MonkeyPatch,
):
    """Successful AI generation saves both messages in one transaction."""

    db = Mock()
    conversation = Mock()

    user_message = Mock()
    user_message.id = 101
    user_message.role = "user"
    user_message.content = "Hello!"

    assistant_message = Mock()
    assistant_message.id = 102
    assistant_message.role = "assistant"
    assistant_message.content = "Hello! How can I help?"

    monkeypatch.setattr(
        chat_module,
        "get_conversation",
        Mock(return_value=conversation),
    )

    monkeypatch.setattr(
        chat_module,
        "get_conversation_messages",
        Mock(return_value=[]),
    )

    monkeypatch.setattr(
        chat_module,
        "is_memory_question",
        Mock(return_value=False),
    )

    monkeypatch.setattr(
        chat_module,
        "process_memory",
        Mock(return_value=None),
    )

    # Keep this unit test isolated from the real database/memory layer.
    monkeypatch.setattr(
        chat_module,
        "get_relevant_memories",
        Mock(return_value=[]),
    )

    add_message_mock = Mock(
        side_effect=[
            user_message,
            assistant_message,
        ]
    )

    monkeypatch.setattr(
        chat_module,
        "add_message",
        add_message_mock,
    )

    service = ChatService()

    monkeypatch.setattr(
        service.ai_service,
        "generate_response",
        Mock(
            return_value="Hello! How can I help?"
        ),
    )

    result = service.chat(
        db=db,
        conversation_id=13,
        user_id=2,
        message="Hello!",
    )

    assert result["conversation_id"] == 13
    assert result["user_message"] is user_message
    assert result["assistant_message"] is assistant_message

    assert add_message_mock.call_count == 2

    assert add_message_mock.call_args_list[0].args[2:] == (
        "user",
        "Hello!",
    )

    assert add_message_mock.call_args_list[1].args[2:] == (
        "assistant",
        "Hello! How can I help?",
    )

    db.commit.assert_called_once()

    db.refresh.assert_any_call(user_message)
    db.refresh.assert_any_call(assistant_message)


def test_chat_rejects_conversation_not_owned_by_user(
    monkeypatch: pytest.MonkeyPatch,
):
    """A user cannot chat in a conversation they do not own."""

    db = Mock()

    get_conversation_mock = Mock(return_value=None)

    monkeypatch.setattr(
        chat_module,
        "get_conversation",
        get_conversation_mock,
    )

    add_message_mock = Mock()

    monkeypatch.setattr(
        chat_module,
        "add_message",
        add_message_mock,
    )

    service = ChatService()

    result = service.chat(
        db=db,
        conversation_id=13,
        user_id=999,
        message="Read someone else's conversation.",
    )

    assert result is None

    get_conversation_mock.assert_called_once_with(
        db,
        13,
        999,
    )

    add_message_mock.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize(
    ("message", "action"),
    [
        ("Change my goal to become an AI researcher.", "update"),
        ("Forget my location.", "delete"),
    ],
)
def test_memory_management_commands_are_handled_without_gemini(
    monkeypatch: pytest.MonkeyPatch,
    message: str,
    action: str,
):
    """Memory management commands should return direct confirmations."""

    db = Mock()

    user_message = Mock()
    assistant_message = Mock()

    monkeypatch.setattr(
        chat_module,
        "get_conversation",
        Mock(return_value=Mock()),
    )

    monkeypatch.setattr(
        chat_module,
        "get_conversation_messages",
        Mock(return_value=[]),
    )

    management_result = {
        "handled": True,
        "action": action,
        "status": "success",
        "response": "Your memory was updated successfully.",
    }

    management_mock = Mock(return_value=management_result)

    monkeypatch.setattr(
        chat_module,
        "process_memory_management",
        management_mock,
    )

    add_message_mock = Mock(
        side_effect=[
            user_message,
            assistant_message,
        ]
    )

    monkeypatch.setattr(
        chat_module,
        "add_message",
        add_message_mock,
    )

    service = ChatService()

    generate_response_mock = Mock(
        return_value="This should not be used."
    )

    monkeypatch.setattr(
        service.ai_service,
        "generate_response",
        generate_response_mock,
    )

    result = service.chat(
        db=db,
        conversation_id=13,
        user_id=7,
        message=message,
    )

    assert result["assistant_message"] is assistant_message

    management_mock.assert_called_once_with(
        db=db,
        user_id=7,
        message=message,
    )

    generate_response_mock.assert_not_called()

    assert add_message_mock.call_count == 2
    db.commit.assert_called_once()


def test_bulk_delete_request_creates_confirmation(
    monkeypatch: pytest.MonkeyPatch,
):
    """Bulk deletion must request confirmation before deleting memories."""

    db = Mock()

    user_message = Mock()
    assistant_message = Mock()

    monkeypatch.setattr(
        chat_module,
        "get_conversation",
        Mock(return_value=Mock()),
    )

    monkeypatch.setattr(
        chat_module,
        "get_conversation_messages",
        Mock(return_value=[]),
    )

    monkeypatch.setattr(
        chat_module,
        "process_memory_management",
        Mock(
            return_value={
                "handled": True,
                "action": "delete_all",
                "status": "confirmation_required",
            }
        ),
    )

    create_request_mock = Mock()

    monkeypatch.setattr(
        chat_module,
        "create_memory_deletion_request",
        create_request_mock,
    )

    add_message_mock = Mock(
        side_effect=[
            user_message,
            assistant_message,
        ]
    )

    monkeypatch.setattr(
        chat_module,
        "add_message",
        add_message_mock,
    )

    service = ChatService()

    generate_response_mock = Mock()

    monkeypatch.setattr(
        service.ai_service,
        "generate_response",
        generate_response_mock,
    )

    result = service.chat(
        db=db,
        conversation_id=13,
        user_id=7,
        message="Forget all my memories.",
    )

    assert result["assistant_message"] is assistant_message

    create_request_mock.assert_called_once_with(
        db=db,
        user_id=7,
    )

    # Inspect the actual response passed to add_message.
    assistant_response = add_message_mock.call_args_list[1].args[3]

    assert "CONFIRM DELETE ALL" in assistant_response

    generate_response_mock.assert_not_called()

    assert add_message_mock.call_count == 2
    db.commit.assert_called_once()


def test_valid_bulk_delete_confirmation_is_processed(
    monkeypatch: pytest.MonkeyPatch,
):
    """A pending request is passed to the confirmation service."""

    db = Mock()

    user_message = Mock()
    assistant_message = Mock()

    pending_request = Mock()
    pending_request.confirmation_token = "test-secret-token"

    monkeypatch.setattr(
        chat_module,
        "get_conversation",
        Mock(return_value=Mock()),
    )

    monkeypatch.setattr(
        chat_module,
        "get_conversation_messages",
        Mock(return_value=[]),
    )

    pending_request_mock = Mock(
        return_value=pending_request
    )

    monkeypatch.setattr(
        chat_module,
        "get_pending_memory_deletion_request",
        pending_request_mock,
    )

    confirmation_mock = Mock(
        return_value={
            "success": True,
            "status": "success",
            "deleted_count": 3,
            "response": "3 saved memories were deleted.",
        }
    )

    monkeypatch.setattr(
        chat_module,
        "confirm_memory_deletion",
        confirmation_mock,
    )

    add_message_mock = Mock(
        side_effect=[
            user_message,
            assistant_message,
        ]
    )

    monkeypatch.setattr(
        chat_module,
        "add_message",
        add_message_mock,
    )

    service = ChatService()

    result = service.chat(
        db=db,
        conversation_id=13,
        user_id=7,
        message="CONFIRM DELETE ALL",
    )

    assert result["assistant_message"] is assistant_message

    pending_request_mock.assert_called_once_with(
        db=db,
        user_id=7,
    )

    confirmation_mock.assert_called_once_with(
        db=db,
        user_id=7,
        confirmation_token="test-secret-token",
        confirmation_phrase="CONFIRM DELETE ALL",
    )

    assert add_message_mock.call_count == 2
    db.commit.assert_called_once()


def test_confirmation_without_pending_request_does_not_delete(
    monkeypatch: pytest.MonkeyPatch,
):
    """Confirmation without an active request must never delete memories."""

    db = Mock()

    user_message = Mock()
    assistant_message = Mock()

    monkeypatch.setattr(
        chat_module,
        "get_conversation",
        Mock(return_value=Mock()),
    )

    monkeypatch.setattr(
        chat_module,
        "get_conversation_messages",
        Mock(return_value=[]),
    )

    monkeypatch.setattr(
        chat_module,
        "get_pending_memory_deletion_request",
        Mock(return_value=None),
    )

    confirmation_mock = Mock()

    monkeypatch.setattr(
        chat_module,
        "confirm_memory_deletion",
        confirmation_mock,
    )

    add_message_mock = Mock(
        side_effect=[
            user_message,
            assistant_message,
        ]
    )

    monkeypatch.setattr(
        chat_module,
        "add_message",
        add_message_mock,
    )

    service = ChatService()

    result = service.chat(
        db=db,
        conversation_id=13,
        user_id=7,
        message="CONFIRM DELETE ALL",
    )

    assert result["assistant_message"] is assistant_message

    confirmation_mock.assert_not_called()

    # Inspect the actual response passed to add_message.
    assistant_response = add_message_mock.call_args_list[1].args[3]

    assert "No active memory deletion confirmation" in assistant_response

    assert add_message_mock.call_count == 2
    db.commit.assert_called_once()
