import json
import logging
from pathlib import Path

from pydantic import ValidationError

from .models import ChatMessage, ConversationState, MessageRole

logger = logging.getLogger(__name__)


class ConversationMemory:
    def __init__(self, state: ConversationState | None = None) -> None:
        self.state = state or ConversationState()

    @property
    def messages(self) -> list[ChatMessage]:
        return self.state.messages

    @messages.setter
    def messages(self, messages: list[ChatMessage]) -> None:
        self.state.messages = messages

    @property
    def summary(self) -> str:
        return self.state.summary

    @summary.setter
    def summary(self, value: str) -> None:
        self.state.summary = value

    def append(self, role: MessageRole, content: str) -> ChatMessage:
        message = ChatMessage(role=role, content=content)
        self.state.messages.append(message)
        return message

    def append_message(self, role: str, content: str) -> ChatMessage:
        return self.append(MessageRole(role), content)

    def pop_if_unanswered(self, message: ChatMessage) -> None:
        if self.state.messages and self.state.messages[-1] == message:
            self.state.messages.pop()

    def build_api_messages(self, system_prompt: str) -> list[dict[str, str]]:
        content = system_prompt
        if self.summary:
            content += f"\n\nPrevious conversation summary:\n{self.summary}"
        return [{"role": "system", "content": content}] + [
            message.as_api_message() for message in self.messages
        ]

    def complete_turn(self) -> None:
        self.state.completed_turns += 1

    def turns(self) -> list[list[ChatMessage]]:
        return [
            self.messages[index:index + 2]
            for index in range(0, len(self.messages), 2)
        ]

    def get_older_and_recent(
        self, keep_recent_turns: int
    ) -> tuple[list[ChatMessage], list[ChatMessage], list[list[ChatMessage]]] | None:
        if not self.messages or len(self.messages) % 2:
            return None
        turns = self.turns()
        if len(turns) <= keep_recent_turns:
            return None
        older = turns[:-keep_recent_turns]
        recent = turns[-keep_recent_turns:]
        older_messages = [message for turn in older for message in turn]
        recent_messages = [message for turn in recent for message in turn]
        return older_messages, recent_messages, older

    def load(self, path: Path, application_prompt_fingerprint: str = "") -> bool:
        if not path.exists():
            return False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            state = ConversationState.model_validate(data)
            if state.application_prompt_fingerprint != application_prompt_fingerprint:
                logger.info(
                    "Discarding conversation memory because its application prompt changed."
                )
                self.state = ConversationState(
                    application_prompt_fingerprint=application_prompt_fingerprint
                )
                return False
            self.state = state
            return True
        except (json.JSONDecodeError, ValidationError, OSError) as exc:
            logger.warning("Could not restore conversation memory from %s: %s", path, exc)
            return False

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(
            self.state.model_dump_json(indent=2),
            encoding="utf-8",
        )
        temporary.replace(path)
