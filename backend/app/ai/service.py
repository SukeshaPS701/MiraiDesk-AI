import logging
import os
import time

from dotenv import load_dotenv
from google import genai

from app.services.context_optimizer import ContextOptimizer
from app.services.response_quality_evaluator import (
    ResponseQualityEvaluator,
)
from app.services.response_relevance_evaluator import (
    ResponseRelevanceEvaluator,
)

load_dotenv()

logger = logging.getLogger(__name__)

class AIServiceError(Exception):
    """Raised when the AI provider cannot generate a response."""

    def __init__(
        self,
        message: str,
        status_code: int = 503,
    ):
        super().__init__(message)
        self.status_code = status_code


# =========================================================
# LOAD ENVIRONMENT VARIABLES
# =========================================================


class AIService:
    """
    Core AI service for MiraiDesk-AI.

    Handles:
    - Basic conversations
    - Conversation history
    - Long-term memories
    - Memory retrieval
    - Context-aware follow-ups
    - General knowledge
    - Gemini AI responses
    """

    def __init__(self):
        # -----------------------------------------------------
        # Gemini configuration
        # -----------------------------------------------------

        self.api_key = os.getenv("GEMINI_API_KEY")

        self.model = os.getenv(
            "GEMINI_MODEL",
            "gemini-3.5-flash-lite"
        )

        self.client = None

        if (
            self.api_key
            and self.api_key.strip()
        ):
            try:
                self.client = genai.Client(
                    api_key=self.api_key
                )

                print(
                    f"[MiraiDesk-AI] Gemini client initialized."
                )
                print(
                    f"[MiraiDesk-AI] Model: {self.model}"
                )

            except Exception as error:
                print(
                    "\n[MiraiDesk-AI] ERROR: "
                    "Could not initialize Gemini client."
                )
                print(
                    f"Error: {error}"
                )

        # Day 65: semantic selection of historical conversation context.
        # Reuses this Gemini client for embeddings.
        self.context_optimizer = ContextOptimizer()

        # Day 66: evaluate structural response quality.
        self.response_quality_evaluator = ResponseQualityEvaluator()

        # Day 67: evaluate semantic relevance of Gemini responses.
        self.response_relevance_evaluator = ResponseRelevanceEvaluator()

    # =========================================================
    # MAIN RESPONSE
    # =========================================================

    def generate_response(
        self,
        message: str,
        conversation_history=None,
        memories=None,
        conversation_summary=None,
    ) -> str:

        if not message or not message.strip():
            return "Please provide a message."

        message = message.strip()

        if conversation_history is None:
            conversation_history = []

        if memories is None:
            memories = []

        message_lower = message.lower()

        # -----------------------------------------------------
        # FORMAT DATA
        # -----------------------------------------------------

        history_data = self.format_conversation_history(
            conversation_history
        )

        memory_data = self.format_memories(
            memories
        )

        recent_user_messages = (
            self.get_recent_user_messages(
                history_data
            )
        )

        # -----------------------------------------------------
        # BASIC RESPONSES
        # -----------------------------------------------------

        basic_response = self.get_basic_response(
            message_lower
        )

        if basic_response:
            return basic_response

        # -----------------------------------------------------
        # MEMORY STATEMENTS
        # -----------------------------------------------------

        memory_statement = self.detect_memory_statement(
            message,
            message_lower
        )

        if memory_statement:
            return memory_statement

        # -----------------------------------------------------
        # MEMORY QUESTIONS
        # -----------------------------------------------------

        memory_response = self.get_memory_response(
            message_lower,
            memory_data
        )

        if memory_response:
            return memory_response

        # -----------------------------------------------------
        # CONTEXT FOLLOW-UP
        # -----------------------------------------------------

        context_response = self.check_context_follow_up(
            message_lower,
            recent_user_messages
        )

        if context_response:
            return context_response

        # -----------------------------------------------------
        # GENERAL KNOWLEDGE
        # -----------------------------------------------------

        general_response = self.get_general_response(
            message_lower
        )

        if general_response:
            return general_response

        # -----------------------------------------------------
        # GEMINI AI
        # -----------------------------------------------------

        # -----------------------------------------------------
        # DAY 65 - SEMANTIC CONVERSATION CONTEXT OPTIMIZATION
        # -----------------------------------------------------

        # Preserve the latest 12 messages and select up to 4 relevant
        # older messages. If embeddings fail, fall back to the latest 12.
        optimized_history = self.context_optimizer.optimize(
            message=message,
            history_data=history_data,
            ai_client=self.client,
        )

        ai_response = self.generate_ai_response(
            message=message,
            history_data=optimized_history,
            memory_data=memory_data,
            conversation_summary=conversation_summary,
        )

        if ai_response:
            return ai_response

        # Never return fallback text as if Gemini succeeded.
        raise AIServiceError(
            "The AI provider could not generate a response.",
            status_code=503,
        )

    # =========================================================
    # BASIC RESPONSES
    # =========================================================

    def get_basic_response(self, message_lower):

        if (
            message_lower == "hello"
            or message_lower == "hi"
            or message_lower.startswith("hello ")
            or message_lower.startswith("hi ")
        ):
            return (
                "Hello Senpai! 👋 I'm MiraiDesk-AI. "
                "How can I help you today?"
            )

        if "who are you" in message_lower:
            return (
                "I'm MiraiDesk-AI, your AI-powered "
                "desktop assistant."
            )

        if "what is miraidesk" in message_lower:
            return (
                "MiraiDesk-AI is an AI assistant project "
                "with authentication, conversations, "
                "message history, long-term memory, "
                "context awareness, and AI capabilities."
            )

        if "how are you" in message_lower:
            return (
                "I'm doing great, Senpai! 🚀 "
                "Ready to work on MiraiDesk-AI."
            )

        return None

    # =========================================================
    # MEMORY STATEMENTS
    # =========================================================

    def detect_memory_statement(
        self,
        message,
        message_lower
    ):
        """Detect clear memory statements, never questions or requests."""

        if not isinstance(message, str) or not isinstance(message_lower, str):
            return None

        cleaned_message = message.strip()
        cleaned_lower = message_lower.strip()

        if not cleaned_message:
            return None

        # A question or advice request must never be interpreted as a
        # statement that should be remembered. This prevents phrases such
        # as "what I want to achieve" from triggering goal detection.
        question_prefixes = (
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
            "should i ",
            "do you ",
            "does ",
            "is there ",
            "are there ",
            "tell me ",
            "suggest ",
            "recommend ",
            "explain ",
        )

        if "?" in cleaned_message:
            return None

        if cleaned_lower.startswith(question_prefixes):
            return None

        # -----------------------------------------------------
        # Favorite language
        # -----------------------------------------------------

        language_patterns = [
            "favorite programming language is",
            "favorite language is",
            "preferred language is",
        ]

        for pattern in language_patterns:
            if pattern in cleaned_lower:
                start = cleaned_lower.index(pattern) + len(pattern)
                language = cleaned_message[start:].strip().rstrip(".! ")

                if language:
                    return (
                        "Got it, Senpai! I'll remember that "
                        "your favorite programming language "
                        f"is {language}."
                    )

        # -----------------------------------------------------
        # Goal
        # -----------------------------------------------------

        goal_patterns = [
            "my goal is",
            "my objective is",
            "i want to achieve",
        ]

        for pattern in goal_patterns:
            if pattern in cleaned_lower:
                start = cleaned_lower.index(pattern) + len(pattern)
                goal = cleaned_message[start:].strip().rstrip(".! ")

                if goal:
                    return (
                        "Got it, Senpai! I'll remember that "
                        f"your goal is {goal}."
                    )

        # -----------------------------------------------------
        # Location
        # -----------------------------------------------------

        location_patterns = [
            "i live in",
            "i am living in",
            "my location is",
        ]

        for pattern in location_patterns:
            if pattern in cleaned_lower:
                start = cleaned_lower.index(pattern) + len(pattern)
                location = cleaned_message[start:].strip().rstrip(".! ")

                if location:
                    return (
                        "Got it, Senpai! I'll remember that "
                        f"you live in {location}."
                    )

        return None

    # =========================================================
    # MEMORY QUESTIONS
    # =========================================================

    def get_memory_response(
        self,
        message_lower,
        memory_data
    ):

        # -----------------------------------------------------
        # GENERAL MEMORY QUESTIONS
        # -----------------------------------------------------

        general_memory_patterns = [
            "what do you remember about me",
            "what do you know about me",
            "show my memories",
            "show my saved memories",
            "tell me about myself",
            "list my memories",
            "what have you remembered about me",
        ]

        if any(
            pattern in message_lower
            for pattern in general_memory_patterns
        ):

            if not memory_data:
                return (
                    "I don't have any saved memories about you yet. "
                    "As we chat, I can remember useful details "
                    "you share with me."
                )

            memory_labels = {
                "favorite_language": "Favorite programming language",
                "goal": "Goal",
                "location": "Location",
            }

            memory_lines = []

            for memory_type, content in memory_data.items():
                label = memory_labels.get(
                    memory_type,
                    memory_type.replace("_", " ").title(),
                )

                memory_lines.append(
                    f"- {label}: {content}"
                )

            return (
                "Here's what I remember about you, Senpai:\n\n"
                + "\n".join(memory_lines)
            )

        # -----------------------------------------------------
        # FAVORITE LANGUAGE
        # -----------------------------------------------------

        if (
            "favorite programming language" in message_lower
            or "favorite language" in message_lower
            or "preferred language" in message_lower
            or "language do i like" in message_lower
        ):

            if "favorite_language" in memory_data:
                return (
                    "Your favorite programming language "
                    f"is {memory_data['favorite_language']}."
                )

            return (
                "I don't think you've told me your favorite "
                "programming language yet."
            )

        # -----------------------------------------------------
        # GOAL
        # -----------------------------------------------------

        if (
            "what is my goal" in message_lower
            or "what am i trying to achieve" in message_lower
            or "what do i want to achieve" in message_lower
            or "what is my objective" in message_lower
        ):

            if "goal" in memory_data:
                return (
                    f"Your goal is {memory_data['goal']}."
                )

            return (
                "I don't think you've told me your goal yet."
            )

        # -----------------------------------------------------
        # LOCATION
        # -----------------------------------------------------

        if (
            "where do i live" in message_lower
            or "where i live" in message_lower
            or "where am i living" in message_lower
            or "what is my location" in message_lower
            or "where is my home" in message_lower
        ):

            if "location" in memory_data:
                return (
                    "You told me that you live in "
                    f"{memory_data['location']}."
                )

            return (
                "I don't think you've told me where you live yet."
            )

        return None

    # =========================================================
    # CONTEXT
    # =========================================================

    def check_context_follow_up(
        self,
        message_lower,
        recent_user_messages
    ):
        """
        Do not generate hardcoded follow-up answers.

        Follow-up meaning depends on the complete sequence of user
        and assistant messages, not only the most recent user message.
        Returning None allows Gemini to resolve references using the
        full conversation history assembled in build_ai_prompt().
        """
        return None

    # =========================================================
    # GENERAL KNOWLEDGE
    # =========================================================

    def get_general_response(
        self,
        message_lower
    ):

        if "capital of japan" in message_lower:
            return (
                "The capital of Japan is Tokyo. 🇯🇵"
            )

        if "capital of india" in message_lower:
            return (
                "The capital of India is New Delhi. 🇮🇳"
            )

        if "what is python" in message_lower:
            return (
                "Python is a high-level, general-purpose "
                "programming language known for its simple "
                "syntax and readability. It is widely used "
                "in web development, automation, data science, "
                "machine learning, and artificial intelligence."
            )

        if (
            "what is artificial intelligence"
            in message_lower
            or message_lower == "what is ai"
            or "what is ai?" in message_lower
        ):
            return (
                "Artificial Intelligence (AI) is a field "
                "of computer science focused on creating "
                "systems that can perform tasks that normally "
                "require human intelligence."
            )

        if "what is machine learning" in message_lower:
            return (
                "Machine Learning is a branch of AI where "
                "computers learn patterns from data and use "
                "those patterns to make predictions or decisions."
            )

        return None

    # =========================================================
    # AI CONTEXT PREPARATION
    # =========================================================

    def get_system_instructions(self):
        """Return the core instructions for MiraiDesk-AI."""

        return """
You are MiraiDesk-AI, a helpful AI desktop assistant.

GENERAL BEHAVIOUR
- Be friendly, accurate, clear, and concise.
- The user may be addressed as Senpai.
- Answer the user's current request directly.
- For programming questions, provide practical explanations
  and correct code when appropriate.
- If uncertain, say so instead of inventing facts.

CONVERSATION CONTEXT AND FOLLOW-UP UNDERSTANDING
- Treat the supplied recent conversation as the authoritative
  context for the current conversation.
- Read the recent conversation in chronological order.
- Resolve references such as "it", "that", "this", "they",
  "the first one", "the second option", and "what about that"
  using the relevant earlier user and assistant messages.
- For follow-up questions, continue the most relevant active
  topic instead of treating the message as an unrelated question.
- Use the assistant's previous answer as context too, including
  lists, recommendations, steps, and options it presented.
- If the user asks "which one", identify the options previously
  discussed before recommending one.
- If the user asks "what should I do next", continue from the
  steps or plan already discussed.
- Do not assume every new message is a follow-up. If it clearly
  introduces a different topic, answer the new topic directly.
- Do not force old conversation details into an unrelated topic.
- If a reference is genuinely ambiguous and the conversation
  does not provide enough information, ask one brief clarifying
  question rather than guessing.

LONG-TERM MEMORY
- Use supplied long-term user memory only when relevant to
  the current request.
- Recent conversation context and long-term memory are different:
  use conversation history to understand what is being discussed,
  and use long-term memory for stable user details when relevant.
- Do not claim to remember information unless it is present
  in the supplied context.
- Do not let an unrelated saved memory override the current
  conversation or the user's latest clarification.

GENERAL KNOWLEDGE
- Answer general knowledge questions normally.
- Do not personalize unrelated questions using personal memories.
"""

    def build_memory_context(self, memory_data):
        """Format long-term memories for the AI prompt."""

        if not memory_data:
            return ""

        memory_context = "\n\nLONG-TERM USER MEMORY:\n"

        for memory_type, content in memory_data.items():
            memory_context += f"{memory_type}: {content}\n"

        return memory_context

    def build_conversation_context(self, history_data):
        """
        Format optimizer-selected messages in chronological order.

        ContextOptimizer already preserves the latest 12 messages and
        appends up to 4 relevant older messages. Do not truncate the
        selected history here, or those older messages would be lost.
        """

        conversation_context = ""

        for index, item in enumerate(history_data, start=1):
            role = str(item.get("role", "user")).upper()
            content = str(item.get("content", "")).strip()

            if not content:
                continue

            conversation_context += (
                f"[Message {index}] {role}: {content}\n"
            )

        return conversation_context

    def build_ai_prompt(
        self,
        message,
        history_data,
        memory_data,
        conversation_summary=None,
    ):
        """Build the complete prompt sent to Gemini."""

        instructions = self.get_system_instructions()

        memory_context = self.build_memory_context(
            memory_data
        )

        conversation_context = self.build_conversation_context(
            history_data
        )

        summary_context = ""

        if conversation_summary and conversation_summary.strip():
            summary_context = (
                "\n\nEARLIER CONVERSATION SUMMARY:\n"
                "This is a summary of older messages from this "
                "same conversation. Use it when relevant to "
                "understand references and maintain continuity. "
                "Recent messages take priority if details conflict. "
                "Do not invent exact wording or details missing "
                "from the summary.\n\n"
                f"{conversation_summary.strip()}"
            )

        return (
            instructions
            + memory_context
            + summary_context
            + "\n\nRECENT CONVERSATION:\n"
            + conversation_context
            + "\n\nCURRENT USER MESSAGE:\n"
            + message
        )


    # =========================================================
    # AI RESPONSE VALIDATION
    # =========================================================

    def validate_ai_response(self, response):
        """Validate, evaluate, and clean AI-generated response text."""

        if not isinstance(response, str):
            logger.warning(
                "Gemini returned an invalid response type: %s",
                type(response).__name__,
            )
            raise AIServiceError(
                "The AI provider returned an invalid response.",
                status_code=502,
            )

        cleaned_response = response.strip()

        if not cleaned_response:
            logger.warning("Gemini returned an empty response.")
            raise AIServiceError(
                "The AI provider returned an empty response.",
                status_code=502,
            )

        # Day 66: structural quality evaluation.
        # Repetition warnings are logged but do not reject usable text.
        try:
            quality_report = self.response_quality_evaluator.evaluate(
                cleaned_response
            )

            logger.info(
                "Response quality evaluated: score=%s issues=%s "
                "characters=%s repeated_lines=%s",
                quality_report.get("score"),
                quality_report.get("issues"),
                quality_report.get("character_count"),
                quality_report.get("repeated_line_count"),
            )

        except Exception:
            # Evaluation must never prevent an otherwise valid response
            # from being returned to the user.
            logger.exception(
                "Response quality evaluation failed; "
                "returning the validated response."
            )

        return cleaned_response


    # =========================================================
    # DAY 68 - ONE-SHOT RESPONSE REFINEMENT
    # =========================================================

    def refine_response_once(
        self,
        message,
        original_response,
        original_relevance_report,
        input_text,
    ):
        """Try one improved candidate and fail safely to the original.

        A candidate is accepted only when:
        - the original relevance report is valid and contains a numeric score;
        - the candidate is a valid non-empty response;
        - candidate semantic relevance improves by at least 0.10; and
        - the candidate's structural quality score is not lower.

        Semantic similarity is only a heuristic. It does not establish
        factual correctness, so the original remains the fallback whenever
        an evaluation is missing, inconclusive, or fails.
        """

        original_score = original_relevance_report.get("score")
        if not isinstance(original_score, (int, float)):
            logger.warning(
                "Day 68 refinement skipped: original relevance score is unavailable."
            )
            return original_response

        # Keep this feature opt-in initially to control extra Gemini usage.
        enabled = os.getenv(
            "MIRAIDESK_ENABLE_RESPONSE_REFINEMENT", "false"
        ).strip().lower() in {"1", "true", "yes", "on"}

        if not enabled:
            logger.info(
                "Day 68 refinement is disabled; returning original response. "
                "Set MIRAIDESK_ENABLE_RESPONSE_REFINEMENT=true to enable one-shot refinement."
            )
            return original_response

        try:
            refinement_prompt = (
                input_text
                + "\n\nRESPONSE REFINEMENT TASK:\n"
                + "The draft answer below may not fully address the current user request.\n"
                + "Rewrite it so it directly and completely answers the current user message.\n"
                + "Use the supplied conversation context when relevant.\n"
                + "Preserve correct useful details, remove irrelevant material, and avoid unsupported claims.\n"
                + "Do not mention this refinement process. Return only the improved answer.\n\n"
                + "DRAFT ANSWER:\n"
                + original_response
            )

            logger.info(
                "Day 68: requesting one response refinement candidate."
            )

            # Exactly one additional generation call; no retry loop here.
            candidate_result = self.client.models.generate_content(
                model=self.model,
                contents=refinement_prompt,
            )
            candidate = self.validate_ai_response(
                getattr(candidate_result, "text", None)
            )

            candidate_relevance = self.response_relevance_evaluator.evaluate(
                question=message,
                response=candidate,
                ai_client=self.client,
            )

            if not candidate_relevance.get("valid"):
                logger.warning(
                    "Day 68 candidate relevance evaluation inconclusive; "
                    "keeping original response. issues=%s",
                    candidate_relevance.get("issues"),
                )
                return original_response

            candidate_score = candidate_relevance.get("score")
            if not isinstance(candidate_score, (int, float)):
                logger.warning(
                    "Day 68 candidate has no numeric relevance score; "
                    "keeping original response."
                )
                return original_response

            # Compare structural quality independently of semantic relevance.
            original_quality = self.response_quality_evaluator.evaluate(
                original_response
            )
            candidate_quality = self.response_quality_evaluator.evaluate(
                candidate
            )
            original_quality_score = original_quality.get("score")
            candidate_quality_score = candidate_quality.get("score")

            if not isinstance(original_quality_score, (int, float)) or not isinstance(
                candidate_quality_score, (int, float)
            ):
                logger.warning(
                    "Day 68 quality comparison unavailable; keeping original response."
                )
                return original_response

            relevance_gain = candidate_score - original_score
            quality_not_worse = candidate_quality_score >= original_quality_score
            meaningful_gain = relevance_gain >= 0.10

            logger.info(
                "Day 68 candidate comparison: original_relevance=%.4f "
                "candidate_relevance=%.4f relevance_gain=%.4f "
                "original_quality=%s candidate_quality=%s",
                original_score,
                candidate_score,
                relevance_gain,
                original_quality_score,
                candidate_quality_score,
            )

            if meaningful_gain and quality_not_worse:
                logger.info(
                    "Day 68 refinement accepted: candidate passed relevance "
                    "improvement and structural quality checks."
                )
                return candidate

            logger.info(
                "Day 68 refinement rejected: candidate did not meet both "
                "conservative comparison checks; keeping original response."
            )
            return original_response

        except Exception:
            logger.exception(
                "Day 68 one-shot refinement failed; keeping original response."
            )
            return original_response


    # =========================================================
    # DAY 49 - RETRY DELAY
    # =========================================================

    def get_retry_delay(self, attempt, error=None):
        """Calculate a bounded retry delay using Retry-After or exponential backoff."""

        max_delay = 10

        # Prefer the provider's Retry-After header when an HTTP response exists.
        response = getattr(error, "response", None)
        headers = getattr(response, "headers", None) or {}

        retry_after = None
        try:
            for header_name, header_value in headers.items():
                if str(header_name).lower() == "retry-after":
                    retry_after = header_value
                    break
        except (AttributeError, TypeError):
            logger.warning("Gemini response headers could not be inspected.")

        if retry_after is not None:
            # Retry-After may be a delay in seconds or an HTTP-date.
            try:
                delay = float(retry_after)
                if delay >= 0:
                    return min(delay, max_delay)
            except (TypeError, ValueError):
                try:
                    from datetime import datetime, timezone
                    from email.utils import parsedate_to_datetime

                    retry_time = parsedate_to_datetime(str(retry_after))
                    if retry_time.tzinfo is None:
                        retry_time = retry_time.replace(tzinfo=timezone.utc)

                    delay = (
                        retry_time - datetime.now(timezone.utc)
                    ).total_seconds()

                    return min(max(delay, 0), max_delay)

                except (TypeError, ValueError, OverflowError):
                    logger.warning(
                        "Gemini returned an invalid Retry-After header; "
                        "using exponential backoff."
                    )

        # Attempts 1 and 2 wait 1 and 2 seconds respectively.
        delay = 2 ** (attempt - 1)
        return min(delay, max_delay)


    # =========================================================
    # GEMINI AI RESPONSE
    # =========================================================

    def generate_ai_response(
        self,
        message,
        history_data,
        memory_data,
        conversation_summary=None,
    ):
        if not self.api_key or not self.api_key.strip():
            logger.error("Gemini API key is missing.")
            raise AIServiceError(
                "AI service is not configured.",
                status_code=503,
            )

        if self.client is None:
            logger.error("Gemini client is unavailable.")
            raise AIServiceError(
                "AI service is not available.",
                status_code=503,
            )

        input_text = self.build_ai_prompt(
            message=message,
            history_data=history_data,
            memory_data=memory_data,
            conversation_summary=conversation_summary,
        )

        max_attempts = 3
        transient_statuses = {429, 500, 502, 503, 504}
        permanent_statuses = {400, 401, 403, 404}

        for attempt in range(1, max_attempts + 1):
            try:
                logger.info(
                    "Calling Gemini model %s (attempt %d/%d).",
                    self.model,
                    attempt,
                    max_attempts,
                )

                response = self.client.models.generate_content(
                    model=self.model,
                    contents=input_text,
                )

                answer = self.validate_ai_response(response.text)
                logger.info("Gemini response validated successfully.")

                # Day 67: evaluate semantic relevance of the original answer.
                # Day 68: optionally try exactly one conservative refinement
                # when the relevance evaluator reports a valid low score.
                try:
                    relevance_report = (
                        self.response_relevance_evaluator.evaluate(
                            question=message,
                            response=answer,
                            ai_client=self.client,
                        )
                    )

                    if relevance_report.get("valid"):
                        logger.info(
                            "Response relevance evaluated: "
                            "score=%s raw_similarity=%s "
                            "relevant=%s threshold=%s issues=%s",
                            relevance_report.get("score"),
                            relevance_report.get("raw_similarity"),
                            relevance_report.get("relevant"),
                            relevance_report.get("threshold"),
                            relevance_report.get("issues"),
                        )

                        if relevance_report.get("relevant") is False:
                            answer = self.refine_response_once(
                                message=message,
                                original_response=answer,
                                original_relevance_report=relevance_report,
                                input_text=input_text,
                            )
                    else:
                        logger.warning(
                            "Response relevance evaluation inconclusive: %s",
                            relevance_report.get("issues"),
                        )
                except Exception:
                    logger.exception(
                        "Response relevance/refinement failed; "
                        "returning the validated original response unchanged."
                    )

                return answer

            except AIServiceError:
                raise

            except Exception as error:
                from google.genai import errors as genai_errors

                raw_status = getattr(error, "code", None)
                if raw_status is None:
                    raw_status = getattr(error, "status_code", None)

                try:
                    status = int(raw_status)
                except (TypeError, ValueError):
                    status = None

                status_text = str(getattr(error, "status", "") or "").upper()

                # Authentication and request configuration failures.
                if status in permanent_statuses or status_text in {
                    "INVALID_ARGUMENT",
                    "UNAUTHENTICATED",
                    "PERMISSION_DENIED",
                }:
                    logger.error(
                        "Gemini rejected the request (type: %s, status: %s).",
                        type(error).__name__,
                        status if status is not None else "unknown",
                    )
                    raise AIServiceError(
                        "The AI provider rejected the request. Check the API key, model, and configuration.",
                        status_code=502,
                    ) from None

                # Retry only recognized temporary HTTP/API failures.
                is_transient = (
                    isinstance(error, genai_errors.ServerError)
                    or status in transient_statuses
                    or status_text in {
                        "RESOURCE_EXHAUSTED",
                        "UNAVAILABLE",
                        "INTERNAL",
                        "DEADLINE_EXCEEDED",
                    }
                )

                if not is_transient:
                    logger.error(
                        "Gemini request failed (type: %s, status: %s).",
                        type(error).__name__,
                        status if status is not None else "unknown",
                    )
                    raise AIServiceError(
                        "The AI provider request failed.",
                        status_code=502,
                    ) from None

                if attempt >= max_attempts:
                    logger.warning(
                        "Gemini remained temporarily unavailable after %d attempts.",
                        max_attempts,
                    )
                    raise AIServiceError(
                        "The AI provider is temporarily unavailable. Please try again.",
                        status_code=503,
                    ) from None

                delay_seconds = self.get_retry_delay(
                    attempt=attempt,
                    error=error,
                )
                logger.warning(
                    "Temporary Gemini failure; retrying in %.2f second(s) "
                    "(attempt %d/%d).",
                    delay_seconds,
                    attempt,
                    max_attempts,
                )
                time.sleep(delay_seconds)

        raise AIServiceError(
            "The AI provider could not generate a response.",
            status_code=503,
        )

    # =========================================================
    # HISTORY
    # =========================================================

    def format_conversation_history(
        self,
        conversation_history
    ):

        history_data = []

        for history_message in conversation_history:

            history_data.append({
                "role": history_message.role,
                "content": history_message.content
            })

        return history_data

    # =========================================================
    # MEMORIES
    # =========================================================

    def format_memories(
        self,
        memories
    ):

        memory_data = {}

        for memory in memories:

            memory_data[
                memory.memory_type
            ] = memory.content

        return memory_data

    # =========================================================
    # RECENT USER MESSAGES
    # =========================================================

    def get_recent_user_messages(
        self,
        history_data,
        limit=10
    ):

        user_messages = []

        for history_message in reversed(
            history_data
        ):

            if history_message["role"] == "user":

                user_messages.append(
                    history_message["content"]
                )

                if len(user_messages) >= limit:
                    break

        return user_messages
