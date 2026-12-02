
import logging

from sqlalchemy.orm import Session

from app.ai.service import AIService

from app.services.conversation_service import (
    get_conversation,
    get_conversation_messages,
    add_message,
)

from app.services.memory_service import (
    process_memory,
    get_memory_type_from_message,
    get_relevant_memories,
    is_memory_question,
)

from app.services.memory_management_service import (
    process_memory_management,
)

from app.services.memory_confirmation_service import (
    CONFIRMATION_PHRASE,
    create_memory_deletion_request,
    confirm_memory_deletion,
    get_pending_memory_deletion_request,
)


logger = logging.getLogger("miraidesk.chat")


class ChatService:

    def __init__(self):
        self.ai_service = AIService()

    def chat(
        self,
        db: Session,
        conversation_id: int,
        user_id: int,
        message: str,
    ):

        # Verify conversation ownership.
        conversation = get_conversation(
            db,
            conversation_id,
            user_id,
        )

        if not conversation:
            return None

        # Load existing history before processing this message.
        history = get_conversation_messages(
            db,
            conversation_id,
        )

        # =====================================================
        # STEP 1: HANDLE BULK MEMORY DELETION CONFIRMATION
        # =====================================================

        if message == CONFIRMATION_PHRASE:

            pending_request = get_pending_memory_deletion_request(
                db=db,
                user_id=user_id,
            )

            if not pending_request:
                ai_response = (
                    "No active memory deletion confirmation was found. "
                    "No memories were deleted. "
                    "If you want to delete all your memories, "
                    "please request it again."
                )

            else:
                confirmation_result = confirm_memory_deletion(
                    db=db,
                    user_id=user_id,
                    confirmation_token=pending_request.confirmation_token,
                    confirmation_phrase=message,
                )

                ai_response = confirmation_result.get(
                    "response",
                    "Your memory deletion confirmation was processed.",
                )

        else:

            # =================================================
            # STEP 2: HANDLE MEMORY MANAGEMENT REQUESTS
            # =================================================

            management_result = process_memory_management(
                db=db,
                user_id=user_id,
                message=message,
            )

            if management_result and management_result.get("handled"):

                action = management_result.get("action")

                # ---------------------------------------------
                # CREATE BULK DELETION CONFIRMATION REQUEST
                # ---------------------------------------------

                if action == "delete_all":

                    create_memory_deletion_request(
                        db=db,
                        user_id=user_id,
                    )

                    ai_response = (
                        "You requested to delete all your saved memories.\n\n"
                        "This action is permanent and cannot be undone.\n\n"
                        "To confirm, type this exact phrase within "
                        "5 minutes:\n\n"
                        f"{CONFIRMATION_PHRASE}\n\n"
                        "No memories have been deleted yet."
                    )

                else:
                    # Handle individual memory management commands.
                    ai_response = management_result.get(
                        "response",
                        "Your memory management request has been processed.",
                    )

            else:

                # =================================================
                # STEP 3: NORMAL CHAT AND MEMORY PROCESSING
                # =================================================

                memories = []

                memory_question = is_memory_question(message)

                if not memory_question:

                    processed_memory = process_memory(
                        db,
                        user_id,
                        message,
                    )

                    if processed_memory:
                        memories = [processed_memory]

                else:

                    memory_type = get_memory_type_from_message(
                        message
                    )

                    memories = get_relevant_memories(
                        db=db,
                        user_id=user_id,
                        memory_type=memory_type,
                        limit=5,
                    )

                # Generate AI response.
                ai_response = self.ai_service.generate_response(
                    message,
                    history,
                    memories,
                )

        # =====================================================
        # STEP 4: SAVE BOTH CHAT MESSAGES
        # =====================================================

        try:

            user_message = add_message(
                db,
                conversation_id,
                "user",
                message,
                commit=False,
            )

            assistant_message = add_message(
                db,
                conversation_id,
                "assistant",
                ai_response,
                commit=False,
            )

            db.commit()

            db.refresh(user_message)
            db.refresh(assistant_message)

        except Exception:

            db.rollback()

            logger.exception(
                "Failed to save chat messages for conversation_id=%s",
                conversation_id,
            )

            raise

        return {
            "conversation_id": conversation_id,
            "user_message": user_message,
            "assistant_message": assistant_message,
        }
