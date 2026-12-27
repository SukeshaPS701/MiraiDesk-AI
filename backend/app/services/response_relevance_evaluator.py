
import logging
import math

from app.services.semantic_memory_service import (
    cosine_similarity,
    get_cached_embeddings,
)

logger = logging.getLogger("miraidesk.response_relevance")


class ResponseRelevanceEvaluator:
    """
    Evaluate semantic relevance between a user's question
    and an AI-generated response.

    Uses Gemini embeddings and cosine similarity.

    This evaluator measures semantic similarity only.
    It does not verify factual correctness.
    """

    DEFAULT_RELEVANCE_THRESHOLD = 0.55

    def __init__(self, threshold=None):
        self.threshold = (
            self.DEFAULT_RELEVANCE_THRESHOLD
            if threshold is None
            else float(threshold)
        )

        if not 0.0 <= self.threshold <= 1.0:
            raise ValueError(
                "Relevance threshold must be between 0 and 1."
            )

    def evaluate(self, question, response, ai_client):
        """
        Evaluate the semantic relevance of a response.

        Returns:
            dict containing:
                valid: whether evaluation succeeded
                score: cosine similarity score
                raw_similarity: original cosine similarity
                relevant: whether score meets threshold
                threshold: configured threshold
                issues: detected evaluation issues
        """

        if not isinstance(question, str):
            return self._invalid_report(
                "invalid_question_type"
            )

        if not isinstance(response, str):
            return self._invalid_report(
                "invalid_response_type"
            )

        cleaned_question = question.strip()
        cleaned_response = response.strip()

        if not cleaned_question:
            return self._invalid_report(
                "empty_question"
            )

        if not cleaned_response:
            return self._invalid_report(
                "empty_response"
            )

        if ai_client is None:
            return self._failed_report(
                "embedding_client_unavailable"
            )

        try:
            embeddings = get_cached_embeddings(
                ai_client=ai_client,
                texts=[
                    cleaned_question,
                    cleaned_response,
                ],
            )

            question_vector = embeddings.get(
                cleaned_question
            )

            response_vector = embeddings.get(
                cleaned_response
            )

            if question_vector is None or response_vector is None:
                return self._failed_report(
                    "missing_embedding"
                )

            similarity = cosine_similarity(
                question_vector,
                response_vector,
            )

            if not math.isfinite(similarity):
                return self._failed_report(
                    "invalid_similarity_score"
                )

            # Day 67:
            # Keep the score aligned with raw cosine similarity.
            # Negative similarity is represented as zero for reporting.
            score = max(
                0.0,
                min(1.0, similarity),
            )

            relevant = score >= self.threshold

            issues = []

            if not relevant:
                issues.append(
                    "low_semantic_relevance"
                )

            report = {
                "valid": True,
                "score": round(score, 4),
                "raw_similarity": round(similarity, 4),
                "relevant": relevant,
                "threshold": self.threshold,
                "issues": issues,
            }

            logger.info(
                "Response relevance evaluated: "
                "score=%.4f raw_similarity=%.4f "
                "threshold=%.4f relevant=%s",
                score,
                similarity,
                self.threshold,
                relevant,
            )

            return report

        except Exception:
            logger.exception(
                "Response relevance evaluation failed."
            )

            return self._failed_report(
                "embedding_evaluation_failed"
            )

    @staticmethod
    def _invalid_report(issue):
        """Return a report for invalid input."""

        return {
            "valid": False,
            "score": None,
            "raw_similarity": None,
            "relevant": None,
            "threshold": None,
            "issues": [issue],
        }

    def _failed_report(self, issue):
        """Return a safe report when evaluation cannot complete."""

        return {
            "valid": False,
            "score": None,
            "raw_similarity": None,
            "relevant": None,
            "threshold": self.threshold,
            "issues": [issue],
        }
