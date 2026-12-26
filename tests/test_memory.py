from pathlib import Path

from neon_bot.memory import ConversationMemory
from neon_bot.models import ConversationState


def test_memory_groups_complete_turns():
    memory = ConversationMemory()
    memory.append_message("user", "one")
    memory.append_message("assistant", "two")
    memory.append_message("user", "three")
    memory.append_message("assistant", "four")

    turns = memory.turns()

    assert len(turns) == 2
    assert [message.role.value for turn in turns for message in turn] == [
        "user", "assistant", "user", "assistant"
    ]


def test_memory_persists_and_restores(tmp_path: Path):
    path = tmp_path / "history.json"
    memory = ConversationMemory()
    memory.append_message("user", "hello")
    memory.append_message("assistant", "hi")
    memory.summary = "Greeting"
    memory.save(path)

    restored = ConversationMemory()
    assert restored.load(path)
    assert restored.summary == "Greeting"
    assert len(restored.messages) == 2
