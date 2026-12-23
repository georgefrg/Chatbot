import os
import logging
from dataclasses import dataclass, field
from typing import Literal, TypedDict
from dotenv import load_dotenv
from openai import (
    OpenAI,
    APIError,
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    RateLimitError
)
    
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S"
)

logger = logging.getLogger(__name__)

class ChatMessage(TypedDict):
    role: Literal["system", "user", "assistant"]
    content: str

@dataclass(frozen=True)
class ChatbotConfig:
    """Stores chatbot configuration and environment variables."""

    api_key: str = field(repr=False)

    base_url: str = "https://api.groq.com/openai/v1"
    model: str = "qwen/qwen3.8-27b"

    summarize_every_n_turns: int = 5
    keep_recent_turns: int = 2

    input_cost_per_million: float | None = None
    output_cost_per_million: float | None = None

    def __post_init__(self):
        if not self.api_key.strip():
            raise ValueError("GROQ_API_KEY cannot be empty.")

        if self.summarize_every_n_turns < 1:
            raise ValueError("Summarization interval must be positive.")

        if self.keep_recent_turns < 1:
            raise ValueError("You must preserve at least one recent turn.")

    @classmethod
    def from_env(cls):
        """Load configuration from the .env file."""

        load_dotenv()

        api_key = os.getenv("GROQ_API_KEY")

        if not api_key or not api_key.strip():
            raise ValueError(
                "Missing GROQ_API_KEY. Add it to your .env file."
            )

        try:
            summarize_interval = int(
                os.getenv("SUMMARIZE_EVERY_N_TURNS", "5")
            )

            keep_recent = int(
                os.getenv("KEEP_RECENT_TURNS", "2")
            )

        except ValueError as exc:
            raise ValueError(
                "Summarization settings must be integers."
            ) from exc

        def read_optional_price(name: str) -> float | None:
            value = os.getenv(name)

            if not value:
                return None

            try:
                price = float(value)
            except ValueError as exc:
                raise ValueError(
                    f"{name} must be a valid number."
                ) from exc

            if price < 0:
                raise ValueError(f"{name} cannot be negative.")

            return price

        return cls(
            api_key=api_key,
            base_url=os.getenv(
                "GROQ_BASE_URL",
                "https://api.groq.com/openai/v1"
            ),
            model=os.getenv(
                "GROQ_MODEL",
                "qwen/qwen3.8-27b"
            ),
            summarize_every_n_turns=summarize_interval,
            keep_recent_turns=keep_recent,
            input_cost_per_million=read_optional_price(
                "INPUT_COST_PER_MILLION"
            ),
            output_cost_per_million=read_optional_price(
                "OUTPUT_COST_PER_MILLION"
            )
        )

class ChatBot:
    """
    Conversational chatbot supporting streaming, conversation
    history, LLM-based summarization and token tracking.
    """

    SYSTEM_PROMPT = (
        "You are a helpful assistant. "
        "Your name is neon_bot. "
        "My name is George. "
        "Introduce yourself in the first message. "
        "Keep answers short."
    )

    def __init__(self, config: ChatbotConfig | None = None):

        """Initialize the API client and chatbot memory."""

        self.config = config or ChatbotConfig.from_env()

        self.llm = OpenAI(
            api_key=self.config.api_key,
            base_url=self.config.base_url,
            timeout=30.0,
            max_retries=2
        )

        self.messages: list[ChatMessage] = []

        self.conversation_summary: str = ""

        self.completed_turns = 0

        self.total_tokens = 0
        self.input_tokens = 0
        self.output_tokens = 0

        logger.info(
            "Chatbot initialized successfully. Model: %s",
            self.config.model
        )

    def build_messages(self) -> list[ChatMessage]:

        """Combine system instructions, summary and recent history."""

        system_content = self.SYSTEM_PROMPT

        if self.conversation_summary:

            system_content += (
                "\n\nPrevious conversation summary:\n"
                f"{self.conversation_summary}"
            )

        return [
            {
                "role": "system",
                "content": system_content
            },
            *self.messages
        ]

    def record_usage(self, usage: object | None) -> None:

        """Update token statistics using API-reported usage."""

        if usage is None:
            return

        prompt_tokens = int(
            getattr(usage, "prompt_tokens", 0) or 0
        )

        completion_tokens = int(
            getattr(usage, "completion_tokens", 0) or 0
        )

        total_tokens = getattr(usage, "total_tokens", None)

        if total_tokens is None:
            total_tokens = prompt_tokens + completion_tokens

        self.input_tokens += prompt_tokens
        self.output_tokens += completion_tokens
        self.total_tokens += int(total_tokens)

    def summarize_messages(self) -> None:

        """
        Summarize older conversation turns while preserving
        the most recent complete user-assistant exchanges.
        """

        if self.completed_turns % self.config.summarize_every_n_turns != 0:
            return

        if not self.messages:
            return

        if len(self.messages) % 2 != 0:
            logger.error(
                "Incomplete conversation pair detected. "
                "Skipping summarization."
            )
            return

        turns = [
            self.messages[index:index + 2]
            for index in range(0, len(self.messages), 2)
        ]

        if len(turns) <= self.config.keep_recent_turns:
            return

        older_turns = turns[:-self.config.keep_recent_turns]

        recent_turns = turns[-self.config.keep_recent_turns:]

        older_messages = [
            message
            for turn in older_turns
            for message in turn
        ]

        recent_messages = [
            message
            for turn in recent_turns
            for message in turn
        ]

        conversation_text = "\n\n".join(
            f"{message['role'].upper()}: {message['content']}"
            for message in older_messages
        )

        summary_prompt = f"""
Previous conversation summary:
{self.conversation_summary or "No previous summary."}

New conversation messages to incorporate:

{conversation_text}
"""

        try:

            response = self.llm.chat.completions.create(
                model=self.config.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Update the existing conversation summary. "
                            "Preserve important facts, user preferences, "
                            "decisions, ongoing tasks and relevant context. "
                            "Be concise. Do not invent information. "
                            "Return only the updated summary."
                        )
                    },
                    {
                        "role": "user",
                        "content": summary_prompt
                    }
                ]
            )

            self.record_usage(response.usage)

            new_summary = response.choices[0].message.content

            if not new_summary or not new_summary.strip():

                logger.warning(
                    "Summarization returned empty content. "
                    "Original history preserved."
                )
                return

            self.conversation_summary = new_summary.strip()

            self.messages = recent_messages

            logger.info(
                "Summarization successful. "
                "Compressed %d turns and retained %d turns.",
                len(older_turns),
                len(recent_turns)
            )

        except APIError:

            logger.exception(
                "Summarization API request failed. "
                "Original conversation history preserved."
            )

        except Exception:

            logger.exception(
                "Unexpected error during summarization."
            )

    def bot(self, message: str) -> str | None:

        """
        Send a user message, stream the assistant response,
        record token usage and update conversation memory.
        """

        user_message: ChatMessage = {
            "role": "user",
            "content": message
        }

        self.messages.append(user_message)

        response_parts: list[str] = []

        usage_received = False

        try:

            response = self.llm.chat.completions.create(
                model=self.config.model,
                messages=self.build_messages(),
                stream=True,
                stream_options={"include_usage": True}
            )

            for chunk in response:

                if chunk.choices:

                    delta = chunk.choices[0].delta.content

                    if delta:

                        print(delta, end="", flush=True)

                        response_parts.append(delta)

                if chunk.usage is not None:

                    self.record_usage(chunk.usage)

                    usage_received = True

            print()

            response_text = "".join(response_parts)

            if not usage_received:

                logger.warning(
                    "The provider did not return streaming token usage. "
                    "Usage statistics may be incomplete."
                )

            self.messages.append({
                "role": "assistant",
                "content": response_text
            })

            self.completed_turns += 1

            logger.info(
                "Completed conversation turn: %d",
                self.completed_turns
            )

            self.summarize_messages()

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

        # Remove the unanswered user message.
        # This prevents incomplete conversation history.
        if self.messages and self.messages[-1] is user_message:

            self.messages.pop()

        return None

    def chat(self) -> None:

        """Run the interactive chatbot conversation."""

        logger.info("Chat session started.")

        while True:

            try:

                user_input = input(
                    "Ask something (type q to terminate): "
                ).strip()

            except (KeyboardInterrupt, EOFError):

                print()
                logger.info("Chat session interrupted.")
                break

            if user_input.lower() == "q":

                logger.info("Chat session terminated.")
                break

            if not user_input:
                continue

            self.bot(user_input)

    def report(self) -> None:

        """Display conversation memory and API usage statistics."""

        print("\n" + "=" * 50)
        print("NEON BOT - SESSION REPORT")
        print("=" * 50)

        print(f"Completed turns: {self.completed_turns}")

        print(f"Messages in memory: {len(self.messages)}")

        print("\nConversation summary:")

        print(
            self.conversation_summary
            if self.conversation_summary
            else "No summary generated."
        )

        print("\nTOKEN USAGE")

        print(f"Input tokens:  {self.input_tokens}")
        print(f"Output tokens: {self.output_tokens}")
        print(f"Total tokens:  {self.total_tokens}")

        # Calculate estimated API cost.
        if (
            self.config.input_cost_per_million is not None
            and self.config.output_cost_per_million is not None
        ):

            estimated_cost = (
                self.input_tokens * self.config.input_cost_per_million
                +
                self.output_tokens * self.config.output_cost_per_million
            ) / 1_000_000

            print(f"\nEstimated API cost: ${estimated_cost:.6f}")

        else:

            print(
                "\nCost estimation not configured. "
                "Set the input and output prices in your .env file."
            )

        print("=" * 50)

def main() -> None:

    """Application entry point."""

    try:

        chatbot = ChatBot()

        chatbot.chat()

        chatbot.report()

    except ValueError as exc:

        logger.error("Configuration error: %s", exc)


if __name__ == "__main__":

    main()