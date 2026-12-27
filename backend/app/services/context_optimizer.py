
import logging

from app.services.semantic_memory_service import (
    get_cached_embeddings,
    cosine_similarity,
)


logger = logging.getLogger("miraidesk.context_optimizer")


# =====================================================
# DAY 65 CONFIGURATION
# =====================================================

RECENT_MESSAGE_LIMIT = 12
MAX_RELEVANT_OLDER_MESSAGES = 4

# Limit embedding work per request.
MAX_OLDER_CANDIDATES = 40

# Independent threshold for conversation messages.
CONVERSATION_SIMILARITY_THRESHOLD = 0.40

# Older-message context budget.
MAX_OLDER_MESSAGE_CHARS = 2000
MAX_TOTAL_OLDER_CONTEXT_CHARS = 4000


# =====================================================
# CONTEXT OPTIMIZER
# =====================================================

class ContextOptimizer:
    """
    Select relevant historical conversation messages.

    Recent messages are always preserved.

    Older messages are ranked using semantic similarity
    and constrained by a character budget.

    Existing conversation summaries remain separate.
    """

    def optimize(
        self,
        message,
        history_data,
        ai_client,
    ):
        """
        Return relevant older messages followed by the
        latest recent messages in chronological order.

        On embedding failure, return recent messages only.
        """

        if not isinstance(history_data, list):
            return []

        if not history_data:
            return []

        # ---------------------------------------------
        # PRESERVE RECENT MESSAGES
        # ---------------------------------------------

        recent_messages = history_data[
            -RECENT_MESSAGE_LIMIT:
        ]

        older_messages = history_data[
            :-RECENT_MESSAGE_LIMIT
        ]

        if not older_messages:
            return recent_messages

        # ---------------------------------------------
        # VALIDATE QUERY AND CLIENT
        # ---------------------------------------------

        if (
            not isinstance(message, str)
            or not message.strip()
            or ai_client is None
        ):
            return recent_messages

        # ---------------------------------------------
        # LIMIT CANDIDATES
        # ---------------------------------------------

        candidates = []

        for index, item in enumerate(older_messages):

            if not isinstance(item, dict):
                continue

            role = str(
                item.get("role", "")
            ).lower()

            content = str(
                item.get("content", "")
            ).strip()

            if role not in ("user", "assistant"):
                continue

            if not content:
                continue

            candidates.append({
                "index": index,
                "role": role,
                "content": content,
            })

        candidates = candidates[
            -MAX_OLDER_CANDIDATES:
        ]

        if not candidates:
            return recent_messages

        # ---------------------------------------------
        # GENERATE OR RETRIEVE EMBEDDINGS
        # ---------------------------------------------

        try:

            query_text = message.strip()

            texts = [query_text] + [
                item["content"]
                for item in candidates
            ]

            embeddings = get_cached_embeddings(
                ai_client=ai_client,
                texts=texts,
            )

            query_vector = embeddings.get(
                query_text
            )

            if query_vector is None:
                raise ValueError(
                    "Query embedding unavailable."
                )

            # -----------------------------------------
            # SCORE HISTORICAL MESSAGES
            # -----------------------------------------

            ranked_messages = []

            for item in candidates:

                content = item["content"]

                message_vector = embeddings.get(
                    content
                )

                if message_vector is None:
                    continue

                similarity = cosine_similarity(
                    query_vector,
                    message_vector,
                )

                if (
                    similarity
                    >= CONVERSATION_SIMILARITY_THRESHOLD
                ):

                    ranked_messages.append({
                        "index": item["index"],
                        "role": item["role"],
                        "content": content,
                        "similarity": similarity,
                    })

            # -----------------------------------------
            # SELECT MOST RELEVANT MESSAGES
            # -----------------------------------------

            ranked_messages.sort(
                key=lambda item: item["similarity"],
                reverse=True,
            )

            selected = ranked_messages[
                :MAX_RELEVANT_OLDER_MESSAGES
            ]

            # -----------------------------------------
            # RESTORE CHRONOLOGICAL ORDER
            # -----------------------------------------

            selected.sort(
                key=lambda item: item["index"]
            )

            # -----------------------------------------
            # APPLY OLDER CONTEXT BUDGET
            # -----------------------------------------

            optimized_history = []

            total_older_chars = 0

            truncation_marker = "\n[Message truncated]"

            for item in selected:

                content = item["content"]

                remaining_budget = (
                    MAX_TOTAL_OLDER_CONTEXT_CHARS
                    - total_older_chars
                )

                if remaining_budget <= 0:
                    break

                allowed_chars = min(
                    MAX_OLDER_MESSAGE_CHARS,
                    remaining_budget,
                )

                if len(content) > allowed_chars:

                    if allowed_chars > len(truncation_marker):
                        content = (
                            content[
                                :allowed_chars
                                - len(truncation_marker)
                            ]
                            + truncation_marker
                        )
                    else:
                        content = content[:allowed_chars]

                optimized_history.append({
                    "role": item["role"],
                    "content": content,
                })

                total_older_chars += len(content)

            # -----------------------------------------
            # APPEND ALL RECENT MESSAGES
            # -----------------------------------------

            optimized_history.extend(
                recent_messages
            )

            # -----------------------------------------
            # LOG OPTIMIZATION RESULTS
            # -----------------------------------------

            logger.info(
                "Context optimization completed: "
                "older_candidates=%s selected=%s "
                "older_chars=%s recent=%s",
                len(candidates),
                len(optimized_history) - len(recent_messages),
                total_older_chars,
                len(recent_messages),
            )

            return optimized_history

        except Exception:

            logger.exception(
                "Context optimization failed. "
                "Using recent conversation history."
            )

            return recent_messages
