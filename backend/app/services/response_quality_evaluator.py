
import logging
import re
from collections import Counter

logger = logging.getLogger("miraidesk.response_quality")


class ResponseQualityEvaluator:
    """
    Evaluate basic structural quality signals in AI responses.

    This evaluator does not determine factual correctness.
    It reports suspicious patterns without automatically
    rejecting responses.
    """

    MIN_RESPONSE_LENGTH = 1
    MAX_REPEATED_LINE_RATIO = 0.50
    MAX_IDENTICAL_SENTENCE_COUNT = 3
    MAX_CONSECUTIVE_DUPLICATE_LINES = 2

    def evaluate(self, response):
        """
        Evaluate a response and return a structured quality report.

        Returns:
            dict containing:
                valid: whether response is usable text
                score: heuristic score from 0 to 100
                issues: list of detected issues
                character_count: response length
                repeated_line_count: duplicate non-empty lines
        """

        issues = []

        if not isinstance(response, str):
            return {
                "valid": False,
                "score": 0,
                "issues": ["invalid_response_type"],
                "character_count": 0,
                "repeated_line_count": 0,
            }

        cleaned = response.strip()

        if len(cleaned) < self.MIN_RESPONSE_LENGTH:
            return {
                "valid": False,
                "score": 0,
                "issues": ["empty_response"],
                "character_count": 0,
                "repeated_line_count": 0,
            }

        lines = [
            line.strip()
            for line in cleaned.splitlines()
            if line.strip()
        ]

        normalized_lines = [
            re.sub(r"\s+", " ", line).casefold()
            for line in lines
        ]

        line_counts = Counter(normalized_lines)

        repeated_line_count = sum(
            count - 1
            for count in line_counts.values()
            if count > 1
        )

        repeated_line_ratio = (
            repeated_line_count / len(normalized_lines)
            if normalized_lines
            else 0
        )

        if repeated_line_count > 0:
            issues.append("duplicate_lines")

        if repeated_line_ratio > self.MAX_REPEATED_LINE_RATIO:
            issues.append("excessive_line_repetition")

        consecutive_duplicates = 1
        maximum_consecutive_duplicates = 1

        for index in range(1, len(normalized_lines)):
            if normalized_lines[index] == normalized_lines[index - 1]:
                consecutive_duplicates += 1
                maximum_consecutive_duplicates = max(
                    maximum_consecutive_duplicates,
                    consecutive_duplicates,
                )
            else:
                consecutive_duplicates = 1

        if (
            maximum_consecutive_duplicates
            > self.MAX_CONSECUTIVE_DUPLICATE_LINES
        ):
            issues.append("consecutive_duplicate_lines")

        sentence_candidates = re.split(
            r"(?<=[.!?])\s+",
            cleaned,
        )

        normalized_sentences = [
            re.sub(r"\s+", " ", sentence).strip().casefold()
            for sentence in sentence_candidates
            if sentence.strip()
        ]

        sentence_counts = Counter(normalized_sentences)

        if any(
            count > self.MAX_IDENTICAL_SENTENCE_COUNT
            for count in sentence_counts.values()
        ):
            issues.append("excessive_sentence_repetition")

        score = 100

        penalties = {
            "duplicate_lines": 10,
            "excessive_line_repetition": 25,
            "consecutive_duplicate_lines": 20,
            "excessive_sentence_repetition": 25,
        }

        for issue in issues:
            score -= penalties.get(issue, 0)

        score = max(0, min(100, score))

        report = {
            "valid": True,
            "score": score,
            "issues": issues,
            "character_count": len(cleaned),
            "repeated_line_count": repeated_line_count,
        }

        logger.debug(
            "Response quality evaluated: score=%s issues=%s",
            score,
            issues,
        )

        return report

    def is_acceptable(self, response):
        """
        Return whether the response is structurally usable.

        Repetition warnings do not automatically make a response
        unacceptable. Only invalid or empty output is rejected.
        """

        report = self.evaluate(response)
        return report["valid"]
