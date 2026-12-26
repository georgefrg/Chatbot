from openai import OpenAI


class APIClient:
    def __init__(self, api_key: str, base_url: str) -> None:
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=30.0,
            max_retries=2,
        )

    def stream_chat(self, model: str, messages: list[dict[str, str]]) -> object:
        return self.client.chat.completions.create(
            model=model,
            messages=messages,
            stream=True,
            stream_options={"include_usage": True},
        )

    def chat(self, model: str, messages: list[dict[str, str]]) -> object:
        return self.client.chat.completions.create(
            model=model,
            messages=messages,
            stream=False,
        )

    def summarize(self, model: str, messages: list[dict[str, str]]) -> object:
        return self.client.chat.completions.create(
            model=model,
            messages=messages,
        )
