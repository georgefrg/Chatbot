from enum import Enum
from typing import List

from pydantic import BaseModel, Field, ValidationInfo, field_validator


class MessageRole(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"


class ChatMessage(BaseModel):
    role: MessageRole
    content: str

    def as_api_message(self) -> dict[str, str]:
        return {"role": self.role.value, "content": self.content}


class WebChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=300)

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be blank")
        return value


class UsageTotals(BaseModel):
    input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)


class ConversationState(BaseModel):
    schema_version: int = Field(default=2, ge=1)
    application_prompt_fingerprint: str = ""
    summary: str = ""
    messages: List[ChatMessage] = Field(default_factory=list)
    completed_turns: int = Field(default=0, ge=0)
    usage: UsageTotals = Field(default_factory=UsageTotals)
    last_prompt_tokens: int = Field(default=0, ge=0)
    estimated_context_tokens: int = Field(default=0, ge=0)

    @field_validator("messages")
    @classmethod
    def validate_complete_pairs(cls, messages: list[ChatMessage], info: ValidationInfo) -> list[ChatMessage]:
        if len(messages) % 2:
            raise ValueError("Conversation history must contain complete user-assistant pairs")
        for index in range(0, len(messages), 2):
            if messages[index].role != MessageRole.USER:
                raise ValueError("Conversation history must start with a user message")
            if messages[index + 1].role != MessageRole.ASSISTANT:
                raise ValueError("Each user message must be followed by an assistant message")
        return messages
