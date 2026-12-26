from types import SimpleNamespace

from neon_bot.chatbot import ChatBot
from neon_bot.config import ChatbotConfig


class FakeAPI:
    def __init__(self, summary="A useful summary.", usage=None):
        self.summary = summary
        self.usage = usage

    def stream_chat(self, model, messages):
        chunk = SimpleNamespace(
            choices=[
                SimpleNamespace(delta=SimpleNamespace(content="Hello"))
            ],
            usage=self.usage,
        )
        return [chunk]

    def summarize(self, model, messages):
        message = SimpleNamespace(content=self.summary)
        choice = SimpleNamespace(message=message)
        return SimpleNamespace(
            choices=[choice],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15),
        )


def make_chatbot(tmp_path, threshold=100):
    config = ChatbotConfig(
        api_key="test-key",
        summarize_threshold_tokens=threshold,
        keep_recent_turns=1,
        memory_file=tmp_path / "history.json",
    )
    bot = ChatBot(config)
    bot.api = FakeAPI()
    return bot


def test_streaming_turn_persists_and_tracks_usage(tmp_path, capsys):
    bot = make_chatbot(tmp_path)
    usage = SimpleNamespace(prompt_tokens=25, completion_tokens=4, total_tokens=29)
    bot.api.usage = usage

    response = bot.bot("Hi")

    assert response == "Hello"
    assert bot.completed_turns == 1
    assert bot.input_tokens == 25
    assert bot.output_tokens == 4
    assert (tmp_path / "history.json").exists()


def test_summarization_compacts_older_turns_and_restores(tmp_path):
    bot = make_chatbot(tmp_path)
    bot.config = bot.config.model_copy(update={"summarize_threshold_tokens": 1})
    bot.memory.append_message("user", "old question")
    bot.memory.append_message("assistant", "old answer")
    bot.memory.append_message("user", "recent question")
    bot.memory.append_message("assistant", "recent answer")
    bot.memory.complete_turn()
    bot.memory.complete_turn()

    bot.summarize_messages()

    assert bot.conversation_summary == "A useful summary."
    assert len(bot.messages) == 2
    assert bot.messages[0].content == "recent question"


def test_threshold_uses_provider_prompt_tokens(tmp_path):
    bot = make_chatbot(tmp_path, threshold=50)
    bot.memory.state.last_prompt_tokens = 49
    assert not bot.should_summarize()
    bot.memory.state.last_prompt_tokens = 50
    assert bot.should_summarize()


def test_system_prompt_does_not_assume_user_name(tmp_path):
    bot = make_chatbot(tmp_path)

    assert "George" not in bot.SYSTEM_PROMPT
    assert "Do not assume or invent the user's name." in bot.SYSTEM_PROMPT
    assert "Your name is Neon." in bot.SYSTEM_PROMPT


def test_web_response_rejects_empty_model_output(tmp_path):
    bot = make_chatbot(tmp_path)
    bot.api.chat = lambda model, messages: SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=""))],
        usage=None,
    )

    response = bot.respond("Hello")

    assert response is None
    assert bot.messages == []


def test_reset_memory_clears_name_and_history(tmp_path):
    bot = make_chatbot(tmp_path)
    bot.memory.append_message("user", "My name is George")
    bot.memory.append_message("assistant", "Hello George")

    bot.reset_memory()

    assert bot.messages == []
    assert bot.conversation_summary == ""
    assert bot.completed_turns == 0
