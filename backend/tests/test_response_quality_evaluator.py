
import pytest

from app.services.response_quality_evaluator import (
    ResponseQualityEvaluator,
)


@pytest.fixture
def evaluator():
    return ResponseQualityEvaluator()


def test_normal_response(evaluator):
    response = "Python is a programming language."
    report = evaluator.evaluate(response)

    assert report["valid"] is True
    assert report["score"] == 100
    assert report["issues"] == []


def test_empty_response(evaluator):
    report = evaluator.evaluate("")

    assert report["valid"] is False
    assert report["score"] == 0
    assert "empty_response" in report["issues"]


def test_whitespace_response(evaluator):
    report = evaluator.evaluate("   \n  ")

    assert report["valid"] is False
    assert report["score"] == 0


def test_invalid_response_type(evaluator):
    report = evaluator.evaluate(None)

    assert report["valid"] is False
    assert report["score"] == 0
    assert "invalid_response_type" in report["issues"]


def test_duplicate_lines_detected(evaluator):
    response = (
        "Python is useful.\n"
        "Python is useful.\n"
        "Machine learning is interesting."
    )

    report = evaluator.evaluate(response)

    assert "duplicate_lines" in report["issues"]
    assert report["score"] < 100


def test_excessive_line_repetition_detected(evaluator):
    response = (
        "Repeated line.\n"
        "Repeated line.\n"
        "Repeated line.\n"
        "Repeated line.\n"
        "Another line."
    )

    report = evaluator.evaluate(response)

    assert "excessive_line_repetition" in report["issues"]


def test_consecutive_duplicate_lines_detected(evaluator):
    response = (
        "Same line.\n"
        "Same line.\n"
        "Same line.\n"
        "Different line."
    )

    report = evaluator.evaluate(response)

    assert "consecutive_duplicate_lines" in report["issues"]


def test_excessive_sentence_repetition_detected(evaluator):
    response = "Python is useful. " * 4

    report = evaluator.evaluate(response)

    assert "excessive_sentence_repetition" in report["issues"]


def test_is_acceptable_for_valid_response(evaluator):
    assert evaluator.is_acceptable("This is a valid response.") is True


def test_is_acceptable_for_empty_response(evaluator):
    assert evaluator.is_acceptable("") is False


def test_repetition_does_not_automatically_reject_response(evaluator):
    response = "Repeated line.\nRepeated line."

    assert evaluator.is_acceptable(response) is True


def test_character_count(evaluator):
    response = "Hello MiraiDesk!"
    report = evaluator.evaluate(response)

    assert report["character_count"] == len(response)


def test_score_never_exceeds_100(evaluator):
    report = evaluator.evaluate("A normal response.")

    assert 0 <= report["score"] <= 100


def test_score_never_goes_below_zero(evaluator):
    response = "Same.\nSame.\nSame.\nSame.\nSame."

    report = evaluator.evaluate(response)

    assert 0 <= report["score"] <= 100
