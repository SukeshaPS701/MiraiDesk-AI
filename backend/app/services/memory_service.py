
import logging
import re

from sqlalchemy.orm import Session

from app.models.memory import Memory
from app.core.exceptions import DatabaseException


logger = logging.getLogger("miraidesk.memory")


# =========================================================
# MEMORY VALIDATION
# =========================================================

def is_valid_memory_content(content: str) -> bool:
    """
    Reject empty or meaningless memory content.
    """

    if not isinstance(content, str):
        return False

    content = content.strip()

    if not content:
        return False

    # Require at least one letter or number.
    if not re.search(r"[A-Za-z0-9]", content):
        return False

    # Reject very short punctuation-like values.
    if content.lower() in {
        "none",
        "null",
        "unknown",
        "nothing",
        "n/a",
        "na",
    }:
        return False

    return True


def is_question_or_request(message: str) -> bool:
    """
    Prevent questions and requests from being stored
    as personal memory statements.
    """

    if not message or not message.strip():
        return True

    text = message.strip().lower()

    # Any explicit question mark prevents automatic storage.
    if "?" in text:
        return True

    request_prefixes = (
        "what ",
        "which ",
        "who ",
        "where ",
        "when ",
        "why ",
        "how ",
        "can you ",
        "could you ",
        "would you ",
        "will you ",
        "should i ",
        "do you ",
        "did you ",
        "am i ",
        "is my ",
        "are my ",
        "suggest ",
        "recommend ",
        "give me ",
        "help me ",
    )

    return text.startswith(request_prefixes)


# =========================================================
# CREATE / UPDATE MEMORY
# =========================================================

def create_memory(
    db: Session,
    user_id: int,
    memory_type: str,
    content: str,
):
    """
    Create a new memory or update the user's
    existing memory of the same type.
    """

    if not is_valid_memory_content(content):
        logger.warning(
            "Rejected invalid memory content for user_id=%s.",
            user_id,
        )
        return None

    if not memory_type or not memory_type.strip():
        return None

    content = content.strip()
    memory_type = memory_type.strip()

    existing_memory = (
        db.query(Memory)
        .filter(
            Memory.user_id == user_id,
            Memory.memory_type == memory_type,
        )
        .order_by(Memory.created_at.desc())
        .first()
    )

    if existing_memory:

        existing_memory.content = content

        try:
            db.commit()
            db.refresh(existing_memory)
            return existing_memory

        except Exception:
            db.rollback()
            raise DatabaseException()

    memory = Memory(
        user_id=user_id,
        memory_type=memory_type,
        content=content,
    )

    db.add(memory)

    try:
        db.commit()
        db.refresh(memory)
        return memory

    except Exception:
        db.rollback()
        raise DatabaseException()


# =========================================================
# GET ALL USER MEMORIES
# =========================================================

def get_user_memories(
    db: Session,
    user_id: int,
):
    """
    Return all memories belonging to a user.
    """

    return (
        db.query(Memory)
        .filter(Memory.user_id == user_id)
        .order_by(Memory.created_at.desc())
        .all()
    )


# =========================================================
# GET MEMORIES BY TYPE
# =========================================================

def get_memories_by_type(
    db: Session,
    user_id: int,
    memory_type: str,
):
    """
    Return all memories of a specific type
    belonging to a user.
    """

    return (
        db.query(Memory)
        .filter(
            Memory.user_id == user_id,
            Memory.memory_type == memory_type,
        )
        .order_by(Memory.created_at.desc())
        .all()
    )


# =========================================================
# GET RELEVANT MEMORY
# =========================================================

def get_relevant_memory(
    db: Session,
    user_id: int,
    memory_type: str,
):
    """
    Return the latest memory of a specific type.
    """

    return (
        db.query(Memory)
        .filter(
            Memory.user_id == user_id,
            Memory.memory_type == memory_type,
        )
        .order_by(Memory.created_at.desc())
        .first()
    )


# =========================================================
# GET MULTIPLE RELEVANT MEMORIES
# =========================================================

def get_relevant_memories(
    db: Session,
    user_id: int,
    memory_type: str = None,
    limit: int = 5,
):
    """
    Retrieve multiple memories belonging to a user.

    If memory_type is provided, retrieve memories
    from that category only.

    Otherwise, retrieve the latest memories across
    all categories.

    User isolation is enforced in the database query.
    """

    if limit <= 0:
        return []

    query = db.query(Memory).filter(
        Memory.user_id == user_id
    )

    if memory_type:
        query = query.filter(
            Memory.memory_type == memory_type
        )

    return (
        query
        .order_by(Memory.created_at.desc())
        .limit(limit)
        .all()
    )


# =========================================================
# DETECT MEMORY TYPE
# =========================================================

def get_memory_type_from_message(
    message: str,
):
    """
    Detect the memory category from a natural-language
    statement or a specific memory question.
    """

    if not message or not message.strip():
        return None

    message_lower = message.lower().strip()

    # -----------------------------------------------------
    # SPECIFIC MEMORY QUESTIONS
    # -----------------------------------------------------

    if any(
        phrase in message_lower
        for phrase in (
            "what is my favorite language",
            "what is my favourite language",
            "what is my favorite programming language",
            "what is my favourite programming language",
            "which language do i like",
            "which programming language do i like",
        )
    ):
        return "favorite_language"

    if any(
        phrase in message_lower
        for phrase in (
            "what is my goal",
            "what is my objective",
            "what is my aim",
            "what do i want to achieve",
            "what am i trying to achieve",
            "what am i working towards",
        )
    ):
        return "goal"

    if any(
        phrase in message_lower
        for phrase in (
            "where do i live",
            "where i live",
            "where am i living",
            "what is my location",
            "where is my home",
        )
    ):
        return "location"

    # -----------------------------------------------------
    # DO NOT CLASSIFY GENERAL QUESTIONS AS STATEMENTS
    # -----------------------------------------------------

    if is_question_or_request(message):
        return None

    # -----------------------------------------------------
    # FAVORITE LANGUAGE STATEMENTS
    # -----------------------------------------------------

    favorite_language_patterns = [
        "my favorite programming language is",
        "my favourite programming language is",
        "my favorite language is",
        "my favourite language is",
        "my preferred programming language is",
        "my preferred language is",
        "favorite programming language is",
        "favorite language is",
        "preferred programming language is",
        "preferred language is",
        "i mainly code in",
        "i mostly code in",
        "i usually code in",
        "i prefer coding in",
        "i love coding in",
        "i like coding in",
        "i code mostly in",
        "i am learning",
        "i'm learning",
        "i am currently learning",
        "i'm currently learning",
        "learning python",
        "learning java",
        "learning c++",
    ]

    if any(
        pattern in message_lower
        for pattern in favorite_language_patterns
    ):
        return "favorite_language"

    # -----------------------------------------------------
    # GOAL STATEMENTS
    # -----------------------------------------------------

    goal_patterns = [
        "my goal is",
        "my objective is",
        "my aim is",
        "i want to achieve",
        "i want to become",
        "i'm trying to become",
        "i am trying to become",
        "i'm planning to become",
        "i am planning to become",
        "i'm working towards",
        "i am working towards",
        "i hope to become",
        "i plan to become",
        "i am pursuing a career as",
        "i'm pursuing a career as",
    ]

    if any(
        pattern in message_lower
        for pattern in goal_patterns
    ):
        return "goal"

    # -----------------------------------------------------
    # LOCATION STATEMENTS
    # -----------------------------------------------------

    location_patterns = [
        "i live in",
        "i am living in",
        "i'm living in",
        "my location is",
        "i'm from",
        "i am from",
        "my hometown is",
        "i stay in",
        "i'm staying in",
        "i am staying in",
    ]

    if any(
        pattern in message_lower
        for pattern in location_patterns
    ):
        return "location"

    return None


# =========================================================
# EXTRACT MEMORY
# =========================================================

def extract_memory_from_message(
    message: str,
    memory_type: str,
):
    """
    Extract memory content from a user statement.

    Only the first sentence after the matching
    memory phrase is stored.
    """

    if (
        not message
        or not message.strip()
        or not memory_type
    ):
        return None

    if is_question_or_request(message):
        return None

    message_lower = message.lower().strip()

    patterns_by_type = {
        "favorite_language": [
            "my favorite programming language is",
            "my favourite programming language is",
            "my favorite language is",
            "my favourite language is",
            "my preferred programming language is",
            "my preferred language is",
            "favorite programming language is",
            "favorite language is",
            "preferred programming language is",
            "preferred language is",
            "i mainly code in",
            "i mostly code in",
            "i usually code in",
            "i prefer coding in",
            "i love coding in",
            "i like coding in",
            "i code mostly in",
            "i am learning",
            "i'm learning",
            "i am currently learning",
            "i'm currently learning",
            "learning python",
            "learning java",
            "learning c++",
        ],

        "goal": [
            "my goal is",
            "my objective is",
            "my aim is",
            "i want to achieve",
            "i want to become",
            "i'm trying to become",
            "i am trying to become",
            "i'm planning to become",
            "i am planning to become",
            "i'm working towards",
            "i am working towards",
            "i hope to become",
            "i plan to become",
            "i am pursuing a career as",
            "i'm pursuing a career as",
        ],

        "location": [
            "i live in",
            "i am living in",
            "i'm living in",
            "my location is",
            "i'm from",
            "i am from",
            "my hometown is",
            "i stay in",
            "i'm staying in",
            "i am staying in",
        ],
    }

    patterns = patterns_by_type.get(
        memory_type,
        [],
    )

    for pattern in patterns:

        if pattern in message_lower:

            start = (
                message_lower.index(pattern)
                + len(pattern)
            )

            content = message[start:].strip()

            # Stop at the first sentence boundary.
            for separator in [". ", "! ", "? ", "\n"]:
                content = content.split(
                    separator,
                    1,
                )[0]

            content = content.strip().rstrip(".!?")

            if is_valid_memory_content(content):
                return content

    return None


# =========================================================
# PROCESS MEMORY
# =========================================================

def process_memory(
    db: Session,
    user_id: int,
    message: str,
):
    """
    Process a user message for long-term memory.

    Steps:
    1. Reject questions and requests.
    2. Detect a supported memory type.
    3. Extract meaningful memory content.
    4. Create or update the memory.
    5. Retrieve the stored memory.
    """

    if not message or not message.strip():
        return None

    # Critical protection: never save questions or requests.
    if is_question_or_request(message):
        return None

    memory_type = get_memory_type_from_message(message)

    if not memory_type:
        return None

    memory_content = extract_memory_from_message(
        message,
        memory_type,
    )

    if not is_valid_memory_content(memory_content):
        return None

    create_memory(
        db=db,
        user_id=user_id,
        memory_type=memory_type,
        content=memory_content,
    )

    return get_relevant_memory(
        db=db,
        user_id=user_id,
        memory_type=memory_type,
    )


# =========================================================
# DETECT MEMORY QUESTION
# =========================================================

def is_memory_question(
    message: str,
):
    """
    Determine whether the user is asking
    about an existing stored memory.

    Recommendation requests should continue to
    semantic retrieval rather than direct memory lookup.
    """

    if not message or not message.strip():
        return False

    message_lower = message.lower().strip()

    # These are advice requests, not direct memory questions.
    recommendation_patterns = [
        "can you suggest",
        "could you suggest",
        "would you suggest",
        "suggest a",
        "suggest some",
        "recommend a",
        "recommend some",
        "give me a roadmap",
        "career roadmap",
        "technical skills should i improve",
        "based on what i want to achieve",
        "based on my goal",
    ]

    if any(
        pattern in message_lower
        for pattern in recommendation_patterns
    ):
        return False

    memory_question_patterns = [
        "what is my goal",
        "what is my objective",
        "what is my aim",
        "what do i want to achieve",
        "what am i trying to achieve",
        "what am i working towards",

        "what is my favorite language",
        "what is my favourite language",
        "what is my favorite programming language",
        "what is my favourite programming language",
        "which language do i like",
        "which programming language do i like",

        "where do i live",
        "where i live",
        "where am i living",
        "what is my location",
        "where is my home",

        "what do you remember about me",
        "what do you know about me",
        "show my memories",
        "show my saved memories",
        "tell me about myself",
        "list my memories",
        "what have you remembered about me",
    ]

    return any(
        pattern in message_lower
        for pattern in memory_question_patterns
    )


# =========================================================
# UPDATE MEMORY
# =========================================================

def update_memory(
    db: Session,
    memory_id: int,
    user_id: int,
    memory_type: str,
    content: str,
):
    """
    Update a memory only if it belongs to the current user.
    """

    if not is_valid_memory_content(content):
        return None

    if not memory_type or not memory_type.strip():
        return None

    memory = (
        db.query(Memory)
        .filter(
            Memory.id == memory_id,
            Memory.user_id == user_id,
        )
        .first()
    )

    if not memory:
        return None

    memory.memory_type = memory_type.strip()
    memory.content = content.strip()

    try:
        db.commit()
        db.refresh(memory)

        return memory

    except Exception:
        db.rollback()
        raise DatabaseException()


# =========================================================
# DELETE MEMORY
# =========================================================

def delete_memory(
    db: Session,
    memory_id: int,
    user_id: int,
):
    """
    Delete a memory only if it belongs to the current user.
    """

    memory = (
        db.query(Memory)
        .filter(
            Memory.id == memory_id,
            Memory.user_id == user_id,
        )
        .first()
    )

    if not memory:
        return None

    try:
        db.delete(memory)
        db.commit()

        return memory

    except Exception:
        db.rollback()
        raise DatabaseException()


# =========================================================
# DELETE ALL USER MEMORIES
# =========================================================

def delete_all_user_memories(
    db: Session,
    user_id: int,
    commit: bool = True,
):
    """
    Delete all saved memories belonging to one user.

    User isolation is enforced directly in the
    database query.

    Args:
        db: Database session.
        user_id: ID of the user whose memories are deleted.
        commit: Whether to commit immediately.

    Returns:
        int: Number of deleted memories.

    When commit=False, the caller controls the transaction.
    This is required for atomic bulk deletion confirmation.
    """

    try:
        query = db.query(Memory).filter(
            Memory.user_id == user_id
        )

        deleted_count = query.count()

        if deleted_count == 0:
            return 0

        query.delete(
            synchronize_session=False
        )

        if commit:
            db.commit()

        return deleted_count

    except Exception:
        db.rollback()
        raise DatabaseException()
