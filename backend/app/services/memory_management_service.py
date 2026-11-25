
import re
from sqlalchemy.orm import Session

from app.services.memory_service import (
    get_relevant_memory,
    update_memory,
    delete_memory,
)


# =========================================================
# MEMORY CATEGORY DEFINITIONS
# =========================================================

MEMORY_CATEGORIES = {
    "favorite_language": [
        "favorite programming language",
        "favourite programming language",
        "favorite language",
        "favourite language",
        "programming language",
    ],
    "goal": [
        "my goal",
        "goal",
        "objective",
        "aim",
    ],
    "location": [
        "my location",
        "location",
        "hometown",
        "city",
    ],
}


# =========================================================
# MEMORY MANAGEMENT INTENT DETECTION
# =========================================================

def detect_memory_management_intent(message: str):
    """
    Detect natural-language memory update and delete commands.

    Returns a structured result without modifying the database.
    """

    if not message or not message.strip():
        return None

    message = message.strip()
    message_lower = message.lower()

    # -----------------------------------------------------
    # PROTECT BULK MEMORY DELETION
    # -----------------------------------------------------

    bulk_delete_patterns = [
        "forget everything about me",
        "forget all my memories",
        "delete all my memories",
        "remove all my memories",
        "clear all my memories",
    ]

    if any(
        pattern in message_lower
        for pattern in bulk_delete_patterns
    ):
        return {
            "handled": True,
            "action": "delete_all",
            "status": "confirmation_required",
            "memory_type": None,
            "content": None,
            "requires_confirmation": True,
            "response": (
                "You are asking to delete all your saved memories. "
                "Please confirm this action explicitly before "
                "anything is deleted."
            ),
        }

    # -----------------------------------------------------
    # DETECT MEMORY CATEGORY
    # -----------------------------------------------------

    memory_type = None

    # Sort aliases by length so longer phrases match first.
    category_patterns = sorted(
        MEMORY_CATEGORIES.items(),
        key=lambda item: max(
            len(alias) for alias in item[1]
        ),
        reverse=True,
    )

    for category, aliases in category_patterns:
        sorted_aliases = sorted(
            aliases,
            key=len,
            reverse=True,
        )

        for alias in sorted_aliases:
            if re.search(
                rf"(?<!\w){re.escape(alias)}(?!\w)",
                message_lower,
            ):
                memory_type = category
                break

        if memory_type:
            break

    # -----------------------------------------------------
    # DETECT DELETE INTENT
    # -----------------------------------------------------

    delete_pattern = re.compile(
        r"\b(?:forget|delete|remove|erase)\b",
        re.IGNORECASE,
    )

    if delete_pattern.search(message_lower):

        if not memory_type:
            return {
                "handled": True,
                "action": "delete",
                "status": "clarification_required",
                "memory_type": None,
                "content": None,
                "requires_confirmation": False,
                "response": (
                    "Which saved memory would you like me to forget? "
                    "Please specify your goal, favorite programming "
                    "language, or location."
                ),
            }

        return {
            "handled": True,
            "action": "delete",
            "status": "pending",
            "memory_type": memory_type,
            "content": None,
            "requires_confirmation": False,
            "response": None,
        }

    # -----------------------------------------------------
    # DETECT UPDATE INTENT
    # -----------------------------------------------------

    update_pattern = re.compile(
        r"\b(?:change|update|replace|modify|set)\b",
        re.IGNORECASE,
    )

    if update_pattern.search(message_lower):

        if not memory_type:
            return {
                "handled": True,
                "action": "update",
                "status": "clarification_required",
                "memory_type": None,
                "content": None,
                "requires_confirmation": False,
                "response": (
                    "Which saved memory would you like to update? "
                    "Please specify your goal, favorite programming "
                    "language, or location."
                ),
            }

        aliases = MEMORY_CATEGORIES[memory_type]

        sorted_aliases = sorted(
            aliases,
            key=len,
            reverse=True,
        )

        for alias in sorted_aliases:

            update_regex = re.compile(
                rf"\b(?:change|update|replace|modify|set)\s+"
                rf"(?:my\s+)?(?:saved\s+)?"
                rf"{re.escape(alias)}"
                rf"\s+(?:to|as|with)\s+(.+)",
                re.IGNORECASE,
            )

            match = update_regex.search(message)

            if match:
                content = match.group(1).strip()
                content = content.rstrip(".!?").strip()

                if not content:
                    break

                return {
                    "handled": True,
                    "action": "update",
                    "status": "pending",
                    "memory_type": memory_type,
                    "content": content,
                    "requires_confirmation": False,
                    "response": None,
                }

        return {
            "handled": True,
            "action": "update",
            "status": "clarification_required",
            "memory_type": memory_type,
            "content": None,
            "requires_confirmation": False,
            "response": (
                "What should I change this memory to? "
                "Please provide the new information."
            ),
        }

    return None


# =========================================================
# EXECUTE MEMORY MANAGEMENT
# =========================================================

def process_memory_management(
    db: Session,
    user_id: int,
    message: str,
):
    """
    Detect and execute a supported memory update or deletion.

    All database operations are restricted to the given user.
    """

    intent = detect_memory_management_intent(message)

    if not intent:
        return None

    # Do not execute incomplete or bulk requests.
    if intent["status"] != "pending":
        return intent

    memory_type = intent["memory_type"]

    # Retrieve only the current user's memory.
    existing_memory = get_relevant_memory(
        db=db,
        user_id=user_id,
        memory_type=memory_type,
    )

    if not existing_memory:
        intent["status"] = "not_found"

        if intent["action"] == "delete":
            intent["response"] = (
                f"I couldn't find a saved "
                f"{memory_type.replace('_', ' ')} memory to forget."
            )
        else:
            intent["response"] = (
                f"I couldn't find an existing "
                f"{memory_type.replace('_', ' ')} memory to update. "
                "Please share that information first."
            )

        return intent

    # -----------------------------------------------------
    # UPDATE EXISTING MEMORY
    # -----------------------------------------------------

    if intent["action"] == "update":

        updated_memory = update_memory(
            db=db,
            memory_id=existing_memory.id,
            user_id=user_id,
            memory_type=memory_type,
            content=intent["content"],
        )

        if not updated_memory:
            intent["status"] = "not_found"
            intent["response"] = (
                "I couldn't update that memory. "
                "Please try again."
            )
            return intent

        intent["status"] = "success"
        intent["response"] = (
            f"Your {memory_type.replace('_', ' ')} "
            f"has been updated successfully to: "
            f"{updated_memory.content}"
        )

        return intent

    # -----------------------------------------------------
    # DELETE EXISTING MEMORY
    # -----------------------------------------------------

    if intent["action"] == "delete":

        deleted_memory = delete_memory(
            db=db,
            memory_id=existing_memory.id,
            user_id=user_id,
        )

        if not deleted_memory:
            intent["status"] = "not_found"
            intent["response"] = (
                "I couldn't delete that memory. "
                "Please try again."
            )
            return intent

        intent["status"] = "success"
        intent["response"] = (
            f"Your saved {memory_type.replace('_', ' ')} "
            "has been deleted successfully."
        )

        return intent

    return None
