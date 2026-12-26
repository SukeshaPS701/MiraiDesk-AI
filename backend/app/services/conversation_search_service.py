
import logging
import re

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.conversation import Conversation
from app.models.message import Message
from app.services.semantic_memory_service import (
    get_cached_embeddings,
    cosine_similarity,
)


logger = logging.getLogger(__name__)


# Candidate limits keep Gemini embedding usage manageable.
MAX_RECENT_CANDIDATES = 100
MAX_KEYWORD_CANDIDATES = 100
MAX_SEARCH_CANDIDATES = 200

MAX_SEARCH_RESULTS = 10
MAX_RESULTS_PER_CONVERSATION = 3

MIN_QUERY_LENGTH = 2
MAX_QUERY_LENGTH = 500

# Reject weak semantic matches.
MIN_RELEVANCE_SCORE = 0.65


# Exclude only conversations explicitly identified as development tests.
EXCLUDED_TEST_TITLE_PATTERNS = (
    "%my first miraidesk chat%",
    "%context edge case test%",
    "%favorite language context test%",
    "%fresh context test%",
    "%day 15 test%",
    "%synthetic summary test%",
)


STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been",
    "being", "but", "by", "can", "could", "did", "do",
    "does", "for", "from", "had", "has", "have", "how",
    "i", "if", "in", "into", "is", "it", "its", "me",
    "my", "of", "on", "or", "our", "please", "should",
    "that", "the", "their", "them", "there", "this",
    "to", "was", "we", "were", "what", "when", "where",
    "which", "who", "why", "will", "with", "would",
    "you", "your",

    # Generic intent words should not dominate project searches.
    "work", "worked", "working", "works",
}


class ConversationSearchError(Exception):
    """Raised when semantic conversation search cannot be completed."""


def _normalize_project_name(text: str) -> str:
    """
    Normalize common spellings of the MiraiDesk-AI project name.

    Supported:
    - MiraiDesk-AI
    - MiraiDesk AI
    - Mirai Desk AI
    """

    return re.sub(
        r"mirai\s*desk\s*[- ]?\s*ai",
        "MiraiDesk-AI",
        text,
        flags=re.IGNORECASE,
    )


def _extract_keywords(text: str) -> set[str]:
    """Extract useful search terms from text."""

    normalized_text = _normalize_project_name(text)

    words = re.findall(
        r"[a-zA-Z0-9_+-]+",
        normalized_text.lower(),
    )

    keywords = {
        word
        for word in words
        if len(word) >= 2 and word not in STOP_WORDS
    }

    return keywords


def _base_candidate_query(db: Session, user_id: int):
    """Build a user-isolated query excluding known test conversations."""

    query = (
        db.query(Message, Conversation.title)
        .join(
            Conversation,
            Message.conversation_id == Conversation.id,
        )
        .filter(
            Conversation.user_id == user_id,
            Message.content.isnot(None),
        )
    )

    for pattern in EXCLUDED_TEST_TITLE_PATTERNS:
        query = query.filter(
            ~Conversation.title.ilike(pattern)
        )

    return query


def _retrieve_candidates(
    db: Session,
    user_id: int,
    query_text: str,
):
    """
    Retrieve candidates using:
    - Recent messages.
    - Message-content keyword matches.
    - Conversation-title keyword matches.
    - Conversation-summary keyword matches.

    Summary matches discover conversations, but returned candidates
    are always actual messages.

    Every retrieval remains restricted to the authenticated user.
    """

    base_query = _base_candidate_query(db, user_id)

    # Retrieve recent messages.
    recent_candidates = (
        base_query
        .order_by(
            Message.created_at.desc(),
            Message.id.desc(),
        )
        .limit(MAX_RECENT_CANDIDATES)
        .all()
    )

    keywords = _extract_keywords(query_text)

    keyword_candidates = []

    if keywords:
        conditions = []

        for keyword in keywords:
            pattern = f"%{keyword}%"

            conditions.append(
                Message.content.ilike(pattern)
            )

            conditions.append(
                Conversation.title.ilike(pattern)
            )

            conditions.append(
                Conversation.summary.ilike(pattern)
            )

        # Retrieve older messages using keywords.
        keyword_candidates = (
            base_query
            .filter(or_(*conditions))
            .order_by(
                Message.created_at.desc(),
                Message.id.desc(),
            )
            .limit(MAX_KEYWORD_CANDIDATES)
            .all()
        )

    # Merge candidates and remove duplicate message IDs.
    combined = {}

    for message, title in recent_candidates + keyword_candidates:

        if not isinstance(message.content, str):
            continue

        content = message.content.strip()

        if not content:
            continue

        combined[message.id] = (message, title)

    return list(combined.values())[:MAX_SEARCH_CANDIDATES]


def _calculate_keyword_boost(
    query_text: str,
    query_keywords: set[str],
    conversation_title: str,
    message_text: str,
) -> float:
    """Calculate keyword relevance boost."""

    normalized_query = _normalize_project_name(query_text)

    searchable_text = (
        f"{conversation_title} {message_text}"
    ).lower()

    searchable_text = _normalize_project_name(searchable_text).lower()

    if not query_keywords:
        return 0.0

    searchable_keywords = _extract_keywords(searchable_text)

    matched_keywords = query_keywords.intersection(
        searchable_keywords
    )

    overlap_ratio = len(matched_keywords) / len(query_keywords)

    # Reward messages containing more distinctive query terms.
    boost = 0.12 * overlap_ratio

    # Exact phrase matches receive an additional boost.
    if normalized_query.lower() in searchable_text:
        boost += 0.05

    # Matching the conversation title adds relevance.
    title_keywords = _extract_keywords(conversation_title)

    if query_keywords.intersection(title_keywords):
        boost += 0.03

    return min(boost, 0.20)


def search_user_conversations(
    db: Session,
    user_id: int,
    query: str,
    ai_client,
    limit: int = MAX_SEARCH_RESULTS,
):
    """
    Search the authenticated user's conversations using hybrid retrieval.

    Combines:
    - Recent-message retrieval.
    - Keyword-based retrieval.
    - Conversation-summary discovery.
    - Gemini semantic embeddings.
    - Conversation-title and summary context.
    - Minimum relevance filtering.
    - Duplicate-result reduction.

    Search results always contain real messages.

    Existing conversations and messages are never modified.
    """

    if not isinstance(query, str):
        raise ValueError("Search query must be text.")

    cleaned_query = _normalize_project_name(query.strip())

    if len(cleaned_query) < MIN_QUERY_LENGTH:
        raise ValueError(
            "Search query must contain at least 2 characters."
        )

    if len(cleaned_query) > MAX_QUERY_LENGTH:
        raise ValueError(
            "Search query cannot exceed 500 characters."
        )

    if not isinstance(limit, int) or isinstance(limit, bool):
        raise ValueError("Result limit must be an integer.")

    if limit < 1 or limit > MAX_SEARCH_RESULTS:
        raise ValueError(
            f"Result limit must be between 1 and {MAX_SEARCH_RESULTS}."
        )

    if ai_client is None:
        raise ConversationSearchError(
            "The embedding service is unavailable."
        )

    try:
        # Step 1: Retrieve candidate messages.
        candidates = _retrieve_candidates(
            db=db,
            user_id=user_id,
            query_text=cleaned_query,
        )

        if not candidates:
            return []

        query_keywords = _extract_keywords(cleaned_query)

        # Step 2: Retrieve summaries for candidate conversations.
        conversation_ids = {
            message.conversation_id
            for message, _ in candidates
        }

        summaries = {}

        if conversation_ids:
            summary_rows = (
                db.query(
                    Conversation.id,
                    Conversation.summary,
                )
                .filter(
                    Conversation.user_id == user_id,
                    Conversation.id.in_(conversation_ids),
                )
                .all()
            )

            summaries = {
                conversation_id: summary or ""
                for conversation_id, summary in summary_rows
            }

        # Step 3: Build embedding context using title, summary and message.
        embedding_text_by_message = {}

        for message, title in candidates:

            message_text = message.content.strip()

            summary = summaries.get(
                message.conversation_id,
                "",
            )

            embedding_text = (
                f"Conversation title: {title or 'Untitled'}\n"
                f"Conversation summary: {summary}\n"
                f"Message: {message_text}"
            )

            embedding_text_by_message[message.id] = embedding_text

        # Step 4: Remove duplicate embedding inputs.
        unique_embedding_texts = list(
            dict.fromkeys(
                [cleaned_query]
                + list(embedding_text_by_message.values())
            )
        )

        # Step 5: Generate or retrieve cached embeddings.
        embeddings = get_cached_embeddings(
            ai_client,
            unique_embedding_texts,
        )

        query_embedding = embeddings.get(cleaned_query)

        if query_embedding is None:
            raise ConversationSearchError(
                "Unable to generate an embedding for the search query."
            )

        # Step 6: Calculate semantic and keyword relevance.
        ranked_results = []

        for message, conversation_title in candidates:

            message_text = message.content.strip()

            embedding_text = embedding_text_by_message[message.id]

            message_embedding = embeddings.get(embedding_text)

            if message_embedding is None:
                continue

            semantic_similarity = cosine_similarity(
                query_embedding,
                message_embedding,
            )

            if semantic_similarity is None:
                continue

            semantic_similarity = float(semantic_similarity)

            keyword_boost = _calculate_keyword_boost(
                query_text=cleaned_query,
                query_keywords=query_keywords,
                conversation_title=conversation_title or "",
                message_text=message_text,
            )

            relevance_score = min(
                semantic_similarity + keyword_boost,
                1.0,
            )

            # Reject weak or unrelated matches.
            if relevance_score < MIN_RELEVANCE_SCORE:
                continue

            ranked_results.append({
                "message_id": message.id,
                "conversation_id": message.conversation_id,
                "conversation_title": conversation_title,
                "role": message.role,
                "content": message_text,
                "created_at": message.created_at,
                "similarity": round(relevance_score, 4),
            })

        # Step 7: Sort by relevance and recency.
        ranked_results.sort(
            key=lambda result: (
                result["similarity"],
                result["created_at"],
                result["message_id"],
            ),
            reverse=True,
        )

        # Step 8: Limit results per conversation.
        final_results = []
        conversation_counts = {}

        for result in ranked_results:

            conversation_id = result["conversation_id"]

            current_count = conversation_counts.get(
                conversation_id,
                0,
            )

            if current_count >= MAX_RESULTS_PER_CONVERSATION:
                continue

            final_results.append(result)

            conversation_counts[conversation_id] = current_count + 1

            if len(final_results) >= limit:
                break

        return final_results

    except ConversationSearchError:
        raise

    except Exception as error:

        logger.exception(
            "Conversation search failed for user_id=%s",
            user_id,
        )

        raise ConversationSearchError(
            "Semantic conversation search is temporarily unavailable."
        ) from error
