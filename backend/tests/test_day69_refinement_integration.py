
from unittest.mock import Mock

import pytest

from app.ai.service import AIService


@pytest.fixture
def ai_service(monkeypatch):
    """Create an isolated AI service with mocked Gemini."""
    monkeypatch.setenv(
        "MIRAIDESK_ENABLE_RESPONSE_REFINEMENT", "true"
    )

    service = AIService()
    service.api_key = "test-api-key"
    service.client = Mock()
    service.model = "test-model"

    service.build_ai_prompt = Mock(return_value="Test prompt")
    service.validate_ai_response = Mock(
        side_effect=lambda value: value.strip()
    )

    service.response_relevance_evaluator = Mock()
    service.response_quality_evaluator = Mock()

    return service


def test_low_relevance_triggers_one_refinement_attempt(ai_service):
    """A low-relevance response should trigger one refinement call."""
    ai_service.client.models.generate_content.side_effect = [
        Mock(text="Original response."),
        Mock(text="Improved response."),
    ]

    ai_service.response_relevance_evaluator.evaluate.side_effect = [
        {
            "valid": True,
            "score": 0.40,
            "relevant": False,
            "issues": ["low_semantic_relevance"],
        },
        {
            "valid": True,
            "score": 0.75,
            "relevant": True,
            "issues": [],
        },
    ]

    ai_service.response_quality_evaluator.evaluate.side_effect = [
        {"score": 80},
        {"score": 90},
    ]

    result = ai_service.generate_ai_response(
        message="Explain RAG.",
        history_data=[],
        memory_data={},
    )

    assert result == "Improved response."
    assert (
        ai_service.client.models.generate_content.call_count == 2
    )
    assert (
        ai_service.response_relevance_evaluator.evaluate.call_count
        == 2
    )


def test_high_relevance_skips_refinement(ai_service):
    """A relevant response should not trigger another Gemini call."""
    ai_service.client.models.generate_content.return_value = Mock(
        text="Relevant original response."
    )

    ai_service.response_relevance_evaluator.evaluate.return_value = {
        "valid": True,
        "score": 0.85,
        "relevant": True,
        "issues": [],
    }

    result = ai_service.generate_ai_response(
        message="Explain artificial intelligence.",
        history_data=[],
        memory_data={},
    )

    assert result == "Relevant original response."
    ai_service.client.models.generate_content.assert_called_once()
    ai_service.response_relevance_evaluator.evaluate.assert_called_once()
    ai_service.response_quality_evaluator.evaluate.assert_not_called()


def test_inconclusive_relevance_preserves_original(ai_service):
    """An inconclusive evaluation should not trigger refinement."""
    ai_service.client.models.generate_content.return_value = Mock(
        text="Original response."
    )

    ai_service.response_relevance_evaluator.evaluate.return_value = {
        "valid": False,
        "score": None,
        "relevant": None,
        "issues": ["embedding_unavailable"],
    }

    result = ai_service.generate_ai_response(
        message="Explain machine learning.",
        history_data=[],
        memory_data={},
    )

    assert result == "Original response."
    ai_service.client.models.generate_content.assert_called_once()


def test_refinement_failure_preserves_original(ai_service):
    """A failed refinement must preserve the original answer."""
    ai_service.client.models.generate_content.side_effect = [
        Mock(text="Original response."),
        RuntimeError("Simulated refinement failure"),
    ]

    ai_service.response_relevance_evaluator.evaluate.return_value = {
        "valid": True,
        "score": 0.30,
        "relevant": False,
        "issues": ["low_semantic_relevance"],
    }

    result = ai_service.generate_ai_response(
        message="Explain neural networks.",
        history_data=[],
        memory_data={},
    )

    assert result == "Original response."
    assert (
        ai_service.client.models.generate_content.call_count == 2
    )


def test_disabled_refinement_preserves_original(ai_service, monkeypatch):
    """Disabling refinement should prevent the extra Gemini call."""
    monkeypatch.setenv(
        "MIRAIDESK_ENABLE_RESPONSE_REFINEMENT", "false"
    )

    ai_service.client.models.generate_content.return_value = Mock(
        text="Original response."
    )

    ai_service.response_relevance_evaluator.evaluate.return_value = {
        "valid": True,
        "score": 0.30,
        "relevant": False,
        "issues": ["low_semantic_relevance"],
    }

    result = ai_service.generate_ai_response(
        message="Explain neural networks.",
        history_data=[],
        memory_data={},
    )

    assert result == "Original response."
    ai_service.client.models.generate_content.assert_called_once()
