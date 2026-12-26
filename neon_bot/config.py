import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, HttpUrl, field_validator


class ChatbotConfig(BaseModel):
    api_key: str = Field(repr=False, min_length=1)
    base_url: str = "https://api.groq.com/openai/v1"
    model: str = "openai/gpt-oss-20b"
    summarize_threshold_tokens: int = Field(default=4000, ge=1)
    keep_recent_turns: int = Field(default=2, ge=1)
    memory_file: Path = Path("neon_bot_history.json")
    input_cost_per_million: float | None = Field(default=None, ge=0)
    output_cost_per_million: float | None = Field(default=None, ge=0)

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("GROQ_BASE_URL cannot be empty")
        return value.rstrip("/")

    @classmethod
    def from_env(cls) -> "ChatbotConfig":
        load_dotenv()
        api_key = os.getenv("GROQ_API_KEY", "").strip()
        if not api_key:
            raise ValueError("Missing GROQ_API_KEY. Add it to your .env file.")

        def positive_int(name: str, default: int) -> int:
            raw = os.getenv(name)
            if raw is None or not raw.strip():
                return default
            try:
                value = int(raw)
            except ValueError as exc:
                raise ValueError(f"{name} must be an integer.") from exc
            if value < 1:
                raise ValueError(f"{name} must be positive.")
            return value

        def optional_float(name: str) -> float | None:
            raw = os.getenv(name)
            if raw is None or not raw.strip():
                return None
            try:
                value = float(raw)
            except ValueError as exc:
                raise ValueError(f"{name} must be a valid number.") from exc
            if value < 0:
                raise ValueError(f"{name} cannot be negative.")
            return value

        memory_file = os.getenv("MEMORY_FILE", "neon_bot_history.json").strip()

        return cls(
            api_key=api_key,
            base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
            model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
            summarize_threshold_tokens=positive_int("SUMMARIZE_THRESHOLD_TOKENS", 4000),
            keep_recent_turns=positive_int("KEEP_RECENT_TURNS", 2),
            memory_file=Path(memory_file),
            input_cost_per_million=optional_float("INPUT_COST_PER_MILLION"),
            output_cost_per_million=optional_float("OUTPUT_COST_PER_MILLION"),
        )
