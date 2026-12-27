
import logging

from sqlalchemy.orm import Session

from app.ai.service import AIService

from app.services.conversation_service import (
    get_conversation,
    get_conversation_messages,
    add_message,
)

from app.services.conversation_summarizer import (
    ConversationSummarizer,
)

from app.services.memory_service import (
    process_memory,
    get_memory_type_from_message,
    get_relevant_memories,
    is_memory_question,
)

from app.services.semantic_memory_service import (
    retrieve_semantic_memories,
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

ALLOWED_MEMORY_TYPES = (
    "goal",
    "favorite_language",
    "location",
)

# Day 64 summarization configuration.
RECENT_MESSAGES_TO_KEEP = 12
MIN_MESSAGES_TO_SUMMARIZE = 8


class ChatService:

    def __init__(self):
        self.ai_service = AIService()

        # Reuse the same Gemini client for summarization.
        self.summarizer = ConversationSummarizer(
            ai_service=self.ai_service
        )

    # =====================================================
    # SAFE MEMORY CONTEXT
    # =====================================================

    def get_memory_context(
        self,
        db: Session,
        user_id: int,
        message: str = None,
        memory_type: str = None,
    ):
        """
        Retrieve relevant memories belonging to the
        authenticated user.
        """

        if (
            memory_type
            and memory_type not in ALLOWED_MEMORY_TYPES
        ):
            return []

        # Category-specific retrieval.
        if memory_type:

            records = get_relevant_memories(
                db=db,
                user_id=user_id,
                memory_type=memory_type,
                limit=1,
            )

            return records[:1] if records else []

        # Semantic retrieval.
        if message and self.ai_service.client:

            semantic_memories = retrieve_semantic_memories(
                db=db,
                user_id=user_id,
                message=message,
                ai_client=self.ai_service.client,
                limit=2,
            )

            if semantic_memories is not None:
                return semantic_memories

            logger.warning(
                "Semantic retrieval unavailable for user_id=%s. "
                "Using category fallback.",
                user_id,
            )

        # Safe category fallback.
        memories = []

        for category in ALLOWED_MEMORY_TYPES:

            records = get_relevant_memories(
                db=db,
                user_id=user_id,
                memory_type=category,
                limit=1,
            )

            if records:
                memories.append(records[0])

        return memories

    # =====================================================
    # DAY 64: INCREMENTAL CONVERSATION SUMMARIZATION
    # =====================================================

    def update_conversation_summary(
        self,
        db: Session,
        conversation,
    ):
        """
        Summarize older messages while preserving the latest
        12 messages.

        Summaries are isolated by conversation.

        The tracking ID is updated only after a valid summary
        has been generated successfully.

        This method never deletes messages or modifies
        long-term user memories.
        """

        try:

            # Refresh the conversation to obtain its latest
            # summary and tracking information.
            db.refresh(conversation)

            messages = get_conversation_messages(
                db,
                conversation.id,
            )

            # Use message IDs for stable chronological ordering.
            messages = sorted(
                messages,
                key=lambda item: item.id,
            )

            if len(messages) <= RECENT_MESSAGES_TO_KEEP:
                return

            # Keep the latest 12 messages untouched.
            older_messages = messages[
                :-RECENT_MESSAGES_TO_KEEP
            ]

            last_summarized_id = (
                conversation.summary_through_message_id or 0
            )

            # Select only messages not already included
            # in the previous cumulative summary.
            unsummarized_messages = [
                item
                for item in older_messages
                if item.id > last_summarized_id
            ]

            # Avoid unnecessary Gemini requests.
            if len(unsummarized_messages) < MIN_MESSAGES_TO_SUMMARIZE:
                return

            logger.info(
                "Generating conversation summary: "
                "conversation_id=%s, message_count=%s",
                conversation.id,
                len(unsummarized_messages),
            )

            new_summary = self.summarizer.summarize_messages(
                messages=unsummarized_messages,
                previous_summary=conversation.summary,
            )

            # Never advance tracking if summarization failed.
            if not isinstance(new_summary, str) or not new_summary.strip():

                logger.warning(
                    "Summary not updated for conversation_id=%s.",
                    conversation.id,
                )

                return

            # Update summary and tracking marker together.
            conversation.summary = new_summary.strip()

            conversation.summary_through_message_id = (
                unsummarized_messages[-1].id
            )

            db.commit()

            db.refresh(conversation)

            logger.info(
                "Conversation summary updated successfully: "
                "conversation_id=%s, through_message_id=%s",
                conversation.id,
                conversation.summary_through_message_id,
            )

        except Exception:

            # Chat messages were already committed separately.
            # A summary failure must not undo the saved chat.
            db.rollback()

            logger.exception(
                "Conversation summarization failed for "
                "conversation_id=%s. Existing summary preserved.",
                conversation.id,
            )

    # =====================================================
    # MAIN CHAT
    # =====================================================

    def chat(
        self,
        db: Session,
        conversation_id: int,
        user_id: int,
        message: str,
    ):

        # -------------------------------------------------
        # VERIFY CONVERSATION OWNERSHIP
        # -------------------------------------------------

        conversation = get_conversation(
            db,
            conversation_id,
            user_id,
        )

        if not conversation:
            return None

        history = get_conversation_messages(
            db,
            conversation_id,
        )

        # Retrieve the summary belonging to this conversation.
        conversation_summary = conversation.summary

        # =================================================
        # STEP 1: BULK DELETION CONFIRMATION
        # =================================================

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
                    confirmation_token=(
                        pending_request.confirmation_token
                    ),
                    confirmation_phrase=message,
                )

                ai_response = confirmation_result.get(
                    "response",
                    "Your memory deletion confirmation was processed.",
                )

        else:

            # =============================================
            # STEP 2: MEMORY MANAGEMENT
            # =============================================

            management_result = process_memory_management(
                db=db,
                user_id=user_id,
                message=message,
            )

            if (
                management_result
                and management_result.get("handled")
            ):

                action = management_result.get("action")

                # Bulk deletion request.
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

                    ai_response = management_result.get(
                        "response",
                        "Your memory management request has been processed.",
                    )

            else:

                # =========================================
                # STEP 3: NORMAL CHAT
                # =========================================

                memory_question = is_memory_question(message)

                if not memory_question:

                    process_memory(
                        db=db,
                        user_id=user_id,
                        message=message,
                    )

                    memories = self.get_memory_context(
                        db=db,
                        user_id=user_id,
                        message=message,
                    )

                else:

                    memory_type = get_memory_type_from_message(
                        message
                    )

                    memories = self.get_memory_context(
                        db=db,
                        user_id=user_id,
                        memory_type=memory_type,
                    )

                # -----------------------------------------
                # GENERATE AI RESPONSE
                # -----------------------------------------

                ai_response = self.ai_service.generate_response(
                    message,
                    history,
                    memories,
                    conversation_summary=conversation_summary,
                )

        # =================================================
        # STEP 4: SAVE CHAT MESSAGES
        # =================================================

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

        # =================================================
        # STEP 5: UPDATE CONVERSATION SUMMARY
        # =================================================

        self.update_conversation_summary(
            db=db,
            conversation=conversation,
        )

        return {
            "conversation_id": conversation_id,
            "user_message": user_message,
            "assistant_message": assistant_message,
        }
