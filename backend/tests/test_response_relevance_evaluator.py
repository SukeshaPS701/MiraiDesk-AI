
import math
from unittest.mock import Mock

import pytest

from app.services.response_relevance_evaluator import (
    ResponseRelevanceEvaluator,
)


@pytest.fixture
def evaluator():
    return ResponseRelevanceEvaluator()


def mock_embeddings(monkeypatch, similarity):
    """Mock embedding retrieval and cosine similarity."""

    monkeypatch.setattr(
        "app.services.response_relevance_evaluator.get_cached_embeddings",
        Mock(
            return_value={
                "What is Python?": [1.0, 0.0],
                "Python is a programming language.": [1.0, 0.0],
                "Unrelated response.": [0.0, 1.0],
            }
        ),
    )

    monkeypatch.setattr(
        "app.services.response_relevance_evaluator.cosine_similarity",
        Mock(return_value=similarity),
    )


def test_default_threshold(evaluator):
    assert evaluator.threshold == 0.55


def test_custom_threshold():
    evaluator = ResponseRelevanceEvaluator(threshold=0.75)

    assert evaluator.threshold == 0.75


@pytest.mark.parametrize("threshold", [-0.1, 1.1])
def test_invalid_threshold(threshold):
    with pytest.raises(ValueError):
        ResponseRelevanceEvaluator(threshold=threshold)


def test_normal_response_is_relevant(evaluator, monkeypatch):
    mock_embeddings(monkeypatch, 0.85)

    report = evaluator.evaluate(
        "What is Python?",
        "Python is a programming language.",
        Mock(),
    )

    assert report["valid"] is True
    assert report["score"] == 0.85
    assert report["raw_similarity"] == 0.85
    assert report["relevant"] is True
    assert report["issues"] == []


def test_low_similarity_is_not_relevant(evaluator, monkeypatch):
    mock_embeddings(monkeypatch, 0.30)

    report = evaluator.evaluate(
        "What is Python?",
        "Unrelated response.",
        Mock(),
    )

    assert report["valid"] is True
    assert report["score"] == 0.30
    assert report["relevant"] is False
    assert "low_semantic_relevance" in report["issues"]


def test_threshold_boundary_is_relevant(evaluator, monkeypatch):
    mock_embeddings(monkeypatch, 0.55)

    report = evaluator.evaluate(
        "What is Python?",
        "Python is a programming language.",
        Mock(),
    )

    assert report["score"] == 0.55
    assert report["relevant"] is True


def test_negative_similarity_is_clamped_to_zero(
    evaluator,
    monkeypatch,
):
    mock_embeddings(monkeypatch, -0.40)

    report = evaluator.evaluate(
        "What is Python?",
        "Unrelated response.",
        Mock(),
    )

    assert report["valid"] is True
    assert report["score"] == 0.0
    assert report["raw_similarity"] == -0.40
    assert report["relevant"] is False


def test_similarity_above_one_is_clamped(
    evaluator,
    monkeypatch,
):
    mock_embeddings(monkeypatch, 1.2)

    report = evaluator.evaluate(
        "What is Python?",
        "Python is a programming language.",
        Mock(),
    )

    assert report["score"] == 1.0
    assert report["raw_similarity"] == 1.2
    assert report["relevant"] is True


def test_invalid_question_type(evaluator):
    report = evaluator.evaluate(
        None,
        "Some response.",
        Mock(),
    )

    assert report["valid"] is False
    assert report["issues"] == ["invalid_question_type"]


def test_invalid_response_type(evaluator):
    report = evaluator.evaluate(
        "What is Python?",
        None,
        Mock(),
    )

    assert report["valid"] is False
    assert report["issues"] == ["invalid_response_type"]


def test_empty_question(evaluator):
    report = evaluator.evaluate(
        "   ",
        "Some response.",
        Mock(),
    )

    assert report["valid"] is False
    assert report["issues"] == ["empty_question"]


def test_empty_response(evaluator):
    report = evaluator.evaluate(
        "What is Python?",
        "   ",
        Mock(),
    )

    assert report["valid"] is False
    assert report["issues"] == ["empty_response"]


def test_missing_ai_client(evaluator):
    report = evaluator.evaluate(
        "What is Python?",
        "Python is a programming language.",
        None,
    )

    assert report["valid"] is False
    assert report["issues"] == [
        "embedding_client_unavailable"
    ]


def test_missing_embedding_is_handled(
    evaluator,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.response_relevance_evaluator.get_cached_embeddings",
        Mock(return_value={}),
    )

    report = evaluator.evaluate(
        "What is Python?",
        "Python is a programming language.",
        Mock(),
    )

    assert report["valid"] is False
    assert report["issues"] == ["missing_embedding"]


def test_embedding_failure_is_handled(
    evaluator,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.services.response_relevance_evaluator.get_cached_embeddings",
        Mock(side_effect=RuntimeError("Embedding failed")),
    )

    report = evaluator.evaluate(
        "What is Python?",
        "Python is a programming language.",
        Mock(),
    )

    assert report["valid"] is False
    assert report["issues"] == [
        "embedding_evaluation_failed"
    ]


def test_non_finite_similarity_is_handled(
    evaluator,
    monkeypatch,
):
    mock_embeddings(monkeypatch, math.nan)

    report = evaluator.evaluate(
        "What is Python?",
        "Python is a programming language.",
        Mock(),
    )

    assert report["valid"] is False
    assert report["issues"] == [
        "invalid_similarity_score"
    ]


def test_embedding_function_receives_cleaned_text(
    evaluator,
    monkeypatch,
):
    embedding_mock = Mock(
        return_value={
            "What is Python?": [1.0, 0.0],
            "Python is a programming language.": [1.0, 0.0],
        }
    )

    monkeypatch.setattr(
        "app.services.response_relevance_evaluator.get_cached_embeddings",
        embedding_mock,
    )

    monkeypatch.setattr(
        "app.services.response_relevance_evaluator.cosine_similarity",
        Mock(return_value=0.90),
    )

    evaluator.evaluate(
        "  What is Python?  ",
        "  Python is a programming language.  ",
        Mock(),
    )

    embedding_mock.assert_called_once_with(
        ai_client=embedding_mock.call_args.kwargs["ai_client"],
        texts=[
            "What is Python?",
            "Python is a programming language.",
        ],
    )
