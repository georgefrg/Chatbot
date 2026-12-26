import logging
import hashlib

from openai import (
    APIError,
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError,
)

from .api_client import APIClient
from .config import ChatbotConfig
from .memory import ConversationMemory
from .models import ConversationState, MessageRole, UsageTotals
from .usage import UsageReporter

logger = logging.getLogger(__name__)


class ChatBot:
    SYSTEM_PROMPT = (
        "You are a helpful assistant. "
        "Your name is Neon. "
        "Do not assume or invent the user's name. "
        "Use the user's name only if they explicitly provide it, "
        "and otherwise address them in a neutral way. "
        "Introduce yourself naturally in the first exchange. "
        "Keep answers short. "
        "Use only facts you are confident are correct. "
        "If information is uncertain or not available, say so clearly "
        "instead of guessing or inventing an answer."
    )

    def __init__(self, config: ChatbotConfig | None = None) -> None:
        self.config = config or ChatbotConfig.from_env()
        self.api = APIClient(self.config.api_key, self.config.base_url)
        self.memory = ConversationMemory()
        self.usage = UsageReporter()
        prompt_fingerprint = hashlib.sha256(self.SYSTEM_PROMPT.encode("utf-8")).hexdigest()
        self.memory.state.application_prompt_fingerprint = prompt_fingerprint
        restored = self.memory.load(
            self.config.memory_file,
            application_prompt_fingerprint=prompt_fingerprint,
        )
        if restored:
            logger.info("Restored conversation memory from %s", self.config.memory_file)
            self.usage.restore(self.memory.state.usage)
        elif self.config.memory_file.exists():
            self._save()

        logger.info("Chatbot initialized successfully. Model: %s", self.config.model)

    def reset_memory(self) -> None:
        prompt_fingerprint = hashlib.sha256(self.SYSTEM_PROMPT.encode("utf-8")).hexdigest()
        self.memory.state = ConversationState(
            application_prompt_fingerprint=prompt_fingerprint
        )
        self.usage.restore(UsageTotals())
        self._save()

    @property
    def messages(self):
        return self.memory.messages

    @property
    def conversation_summary(self) -> str:
        return self.memory.summary

    @property
    def completed_turns(self) -> int:
        return self.memory.state.completed_turns

    @property
    def total_tokens(self) -> int:
        return self.usage.totals.total_tokens

    @property
    def input_tokens(self) -> int:
        return self.usage.totals.input_tokens

    @property
    def output_tokens(self) -> int:
        return self.usage.totals.output_tokens

    def build_messages(self) -> list[dict[str, str]]:
        return self.memory.build_api_messages(self.SYSTEM_PROMPT)

    def respond(self, message: str) -> str | None:
        """Send one web/API chat turn without streaming or printing."""
        user_message = self.memory.append(MessageRole.USER, message)
        try:
            response = self.api.chat(self.config.model, self.build_messages())
            response_text = (response.choices[0].message.content or "").strip()
            if not response_text:
                logger.warning("The model returned empty response content.")
                self.memory.pop_if_unanswered(user_message)
                self._save()
                return None

            self.usage.record(response.usage)
            if getattr(response.usage, "prompt_tokens", 0):
                self.memory.state.last_prompt_tokens = int(response.usage.prompt_tokens)

            self.memory.append(MessageRole.ASSISTANT, response_text)
            self.memory.complete_turn()
            self._save()
            if self.should_summarize():
                self.summarize_messages()
            self._save()
            return response_text
        except APIError as exc:
            logger.exception("API request failed.")
            self.memory.pop_if_unanswered(user_message)
            self._save()
            raise exc
        except Exception:
            logger.exception("Unexpected chatbot error.")
            self.memory.pop_if_unanswered(user_message)
            self._save()
            raise

    def _estimate_context_tokens(self) -> int:
        text = self.SYSTEM_PROMPT
        if self.memory.summary:
            text += "\n" + self.memory.summary
        text += "\n".join(message.content for message in self.memory.messages)
        return max(1, (len(text) + 3) // 4)

    def should_summarize(self) -> bool:
        prompt_tokens = self.memory.state.last_prompt_tokens
        if prompt_tokens > 0:
            context_tokens = prompt_tokens
        else:
            context_tokens = self._estimate_context_tokens()
        self.memory.state.estimated_context_tokens = context_tokens
        return context_tokens >= self.config.summarize_threshold_tokens

    def summarize_messages(self) -> None:
        result = self.memory.get_older_and_recent(self.config.keep_recent_turns)
        if result is None:
            return

        older_messages, recent_messages, older_turns = result
        conversation_text = "\n\n".join(
            f"{message.role.value.upper()}: {message.content}"
            for message in older_messages
        )
        summary_prompt = (
            f"Previous conversation summary:\n{self.memory.summary or 'No previous summary.'}\n\n"
            f"New conversation messages to incorporate:\n\n{conversation_text}"
        )

        try:
            response = self.api.summarize(
                self.config.model,
                [
                    {
                        "role": "system",
                        "content": (
                            "Update the existing conversation summary. Preserve important facts, "
                            "user preferences, decisions, ongoing tasks and relevant context. "
                            "Be concise. Do not invent information. Return only the updated summary."
                        ),
                    },
                    {"role": "user", "content": summary_prompt},
                ],
            )
            self.usage.record(response.usage)

            new_summary = response.choices[0].message.content
            if not new_summary or not new_summary.strip():
                logger.warning("Summarization returned empty content. History preserved.")
                return

            self.memory.summary = new_summary.strip()
            self.memory.messages = recent_messages
            self.memory.state.estimated_context_tokens = self._estimate_context_tokens()
            self._save()
            logger.info(
                "Summarization successful. Compressed %d turns and retained %d turns.",
                len(older_turns),
                len(recent_messages) // 2,
            )
        except APIError:
            logger.exception("Summarization API request failed. Original history preserved.")
        except Exception:
            logger.exception("Unexpected error during summarization.")

    def bot(self, message: str) -> str | None:
        user_message = self.memory.append(MessageRole.USER, message)
        response_parts: list[str] = []
        usage_received = False

        try:
            response = self.api.stream_chat(self.config.model, self.build_messages())
            for chunk in response:
                if chunk.choices:
                    delta = chunk.choices[0].delta.content
                    if delta:
                        print(delta, end="", flush=True)
                        response_parts.append(delta)
                if chunk.usage is not None:
                    prompt_tokens, _, _ = self.usage.record(chunk.usage)
                    if prompt_tokens:
                        self.memory.state.last_prompt_tokens = prompt_tokens
                    usage_received = True

            print()
            response_text = "".join(response_parts)
            if not usage_received:
                logger.warning("The provider did not return streaming token usage. Using estimate.")

            self.memory.append(MessageRole.ASSISTANT, response_text)
            self.memory.complete_turn()
            self.memory.state.usage = self.usage.totals.model_copy(deep=True)
            if not usage_received:
                self.memory.state.estimated_context_tokens = self._estimate_context_tokens()
                self.memory.state.last_prompt_tokens = 0

            self._save()
            logger.info("Completed conversation turn: %d", self.completed_turns)

            if self.should_summarize():
                self.summarize_messages()

            self._save()
            return response_text

        except AuthenticationError:
            logger.exception("API authentication failed.")
            print("\nAuthentication failed. Check your API key.")
        except RateLimitError:
            logger.exception("API rate limit exceeded.")
            print("\nRate limit exceeded. Try again later.")
        except (APIConnectionError, APITimeoutError):
            logger.exception("API connection failed.")
            print("\nConnection problem. Check your internet.")
        except APIError as exc:
            logger.exception("API request failed.")
            print(f"\nAPI error: {exc}")
        except Exception:
            logger.exception("Unexpected chatbot error.")
            print("\nAn unexpected error occurred.")

        self.memory.pop_if_unanswered(user_message)
        self._save()
        return None

    def _save(self) -> None:
        self.memory.state.usage = self.usage.totals.model_copy(deep=True)
        try:
            self.memory.save(self.config.memory_file)
        except OSError as exc:
            logger.error("Could not persist conversation memory to %s: %s", self.config.memory_file, exc)

    def chat(self) -> None:
        logger.info("Chat session started.")
        while True:
            try:
                user_input = input("Ask something (type q to terminate): ").strip()
            except (KeyboardInterrupt, EOFError):
                print()
                logger.info("Chat session interrupted.")
                break
            if user_input.lower() == "q":
                logger.info("Chat session terminated.")
                break
            if user_input:
                self.bot(user_input)

    def report(self) -> None:
        print("\n" + "=" * 50)
        print("NEON BOT - SESSION REPORT")
        print("=" * 50)
        print(f"Completed turns: {self.completed_turns}")
        print(f"Messages in memory: {len(self.messages)}")
        print("\nConversation summary:")
        print(self.conversation_summary or "No summary generated.")
        print("\nTOKEN USAGE")
        print(f"Input tokens:  {self.input_tokens}")
        print(f"Output tokens: {self.output_tokens}")
        print(f"Total tokens:  {self.total_tokens}")
        if (
            self.config.input_cost_per_million is not None
            and self.config.output_cost_per_million is not None
        ):
            estimated_cost = (
                self.input_tokens * self.config.input_cost_per_million
                + self.output_tokens * self.config.output_cost_per_million
            ) / 1_000_000
            print(f"\nEstimated API cost: ${estimated_cost:.6f}")
        else:
            print("\nCost estimation not configured. Set input and output prices in your .env file.")
        print("=" * 50)
