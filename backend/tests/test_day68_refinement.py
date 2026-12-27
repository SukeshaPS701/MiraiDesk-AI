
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
    service.client = Mock()
    service.model = "test-model"

    service.validate_ai_response = Mock(
        side_effect=lambda value: value.strip()
    )

    service.response_relevance_evaluator = Mock()
    service.response_quality_evaluator = Mock()

    return service


def test_refinement_accepts_meaningfully_better_candidate(ai_service):
    original = "The original answer."
    candidate = "The improved answer."

    ai_service.client.models.generate_content.return_value = Mock(
        text=candidate
    )

    ai_service.response_relevance_evaluator.evaluate.return_value = {
        "valid": True,
        "score": 0.70,
        "relevant": True,
        "issues": [],
    }

    ai_service.response_quality_evaluator.evaluate.return_value = {
        "score": 90
    }

    result = ai_service.refine_response_once(
        message="Explain RAG.",
        original_response=original,
        original_relevance_report={"score": 0.50},
        input_text="Explain RAG.",
    )

    assert result == candidate
    ai_service.client.models.generate_content.assert_called_once()


def test_refinement_rejects_candidate_without_enough_gain(ai_service):
    original = "The original answer."

    ai_service.client.models.generate_content.return_value = Mock(
        text="A slightly changed answer."
    )

    ai_service.response_relevance_evaluator.evaluate.return_value = {
        "valid": True,
        "score": 0.55,
        "relevant": True,
        "issues": [],
    }

    ai_service.response_quality_evaluator.evaluate.return_value = {
        "score": 90
    }

    result = ai_service.refine_response_once(
        message="Explain RAG.",
        original_response=original,
        original_relevance_report={"score": 0.50},
        input_text="Explain RAG.",
    )

    assert result == original
    ai_service.client.models.generate_content.assert_called_once()


def test_refinement_rejects_candidate_with_lower_quality(ai_service):
    original = "The original answer."

    ai_service.client.models.generate_content.return_value = Mock(
        text="A candidate with lower structural quality."
    )

    ai_service.response_relevance_evaluator.evaluate.return_value = {
        "valid": True,
        "score": 0.75,
        "relevant": True,
        "issues": [],
    }

    ai_service.response_quality_evaluator.evaluate.side_effect = [
        {"score": 90},
        {"score": 80},
    ]

    result = ai_service.refine_response_once(
        message="Explain RAG.",
        original_response=original,
        original_relevance_report={"score": 0.50},
        input_text="Explain RAG.",
    )

    assert result == original
    ai_service.client.models.generate_content.assert_called_once()


def test_refinement_failure_preserves_original_response(ai_service):
    original = "The original answer."

    ai_service.client.models.generate_content.side_effect = RuntimeError(
        "Simulated Gemini failure"
    )

    result = ai_service.refine_response_once(
        message="Explain RAG.",
        original_response=original,
        original_relevance_report={"score": 0.30},
        input_text="Explain RAG.",
    )

    assert result == original
    ai_service.client.models.generate_content.assert_called_once()


def test_refinement_disabled_preserves_original_response(
    ai_service, monkeypatch
):
    monkeypatch.setenv(
        "MIRAIDESK_ENABLE_RESPONSE_REFINEMENT", "false"
    )

    original = "The original answer."

    result = ai_service.refine_response_once(
        message="Explain RAG.",
        original_response=original,
        original_relevance_report={"score": 0.30},
        input_text="Explain RAG.",
    )

    assert result == original
    ai_service.client.models.generate_content.assert_not_called()
