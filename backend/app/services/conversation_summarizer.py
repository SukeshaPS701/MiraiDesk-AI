
import logging

from app.ai.service import AIService


logger = logging.getLogger("miraidesk.summarizer")


class ConversationSummarizer:
    """
    Generates incremental summaries of older conversation messages.

    This service does not access or modify long-term user memories.
    """

    def __init__(self, ai_service=None):
        self.ai_service = ai_service or AIService()

    def summarize_messages(
        self,
        messages,
        previous_summary=None,
    ):
        """
        Summarize a batch of older conversation messages.

        Returns a summary string, or None if summarization fails.
        """

        if not messages:
            return previous_summary

        if not self.ai_service.client:
            logger.warning(
                "Summarization skipped: Gemini client unavailable."
            )
            return None

        conversation_text = []

        for message in messages:
            role = str(
                getattr(message, "role", "")
            ).strip().upper()

            content = str(
                getattr(message, "content", "")
            ).strip()

            if not content:
                continue

            if role not in ("USER", "ASSISTANT"):
                continue

            conversation_text.append(
                f"{role}: {content}"
            )

        if not conversation_text:
            return previous_summary

        previous_context = (
            previous_summary.strip()
            if previous_summary
            else "No previous summary exists."
        )

        prompt = f"""
You are a conversation summarization engine.

Your task is to create a concise, accurate, cumulative
summary of a conversation.

PREVIOUS SUMMARY:
{previous_context}

NEW CONVERSATION MESSAGES:
{chr(10).join(conversation_text)}

IMPORTANT INSTRUCTIONS:

1. Preserve the main topics discussed.
2. Preserve important decisions and conclusions.
3. Preserve user preferences relevant to this conversation.
4. Preserve project names and technical details.
5. Preserve plans, tasks, and their progress.
6. Preserve unresolved questions and pending actions.
7. Preserve important references needed for future follow-ups.
8. Distinguish user statements from assistant suggestions.
9. Do not invent information.
10. Do not convert assistant suggestions into confirmed user decisions.
11. Do not include unrelated speculation.
12. Do not include sensitive information unless essential
    to understanding the conversation.
13. Merge the previous summary with the new messages.
14. Remove outdated or contradicted details when a newer
    explicit correction is present.
15. Use concise, structured paragraphs or bullet points.

Return only the updated summary.
"""

        try:
            response = (
                self.ai_service.client.models.generate_content(
                    model=self.ai_service.model,
                    contents=prompt,
                )
            )

            summary = getattr(
                response,
                "text",
                None,
            )

            if not isinstance(summary, str):
                logger.warning(
                    "Gemini returned an invalid summary."
                )
                return None

            summary = summary.strip()

            if not summary:
                logger.warning(
                    "Gemini returned an empty summary."
                )
                return None

            logger.info(
                "Conversation summary generated successfully."
            )

            return summary

        except Exception:
            logger.exception(
                "Conversation summarization failed."
            )
            return None
