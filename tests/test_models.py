import pytest
from pydantic import ValidationError

from neon_bot.config import ChatbotConfig
from neon_bot.models import ChatMessage, ConversationState, MessageRole


def test_config_rejects_empty_api_key():
    with pytest.raises(ValidationError):
        ChatbotConfig(api_key="")


def test_config_rejects_invalid_threshold():
    with pytest.raises(ValidationError):
        ChatbotConfig(api_key="test", summarize_threshold_tokens=0)


def test_conversation_state_rejects_incomplete_pair():
    with pytest.raises(ValidationError):
        ConversationState(messages=[ChatMessage(role=MessageRole.USER, content="hello")])
