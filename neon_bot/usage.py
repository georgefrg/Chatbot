from .models import UsageTotals


class UsageReporter:
    def __init__(self) -> None:
        self.totals = UsageTotals()

    def record(self, usage: object | None) -> tuple[int, int, int]:
        if usage is None:
            return 0, 0, 0

        prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
        total_tokens = getattr(usage, "total_tokens", None)
        if total_tokens is None:
            total_tokens = prompt_tokens + completion_tokens

        self.totals.input_tokens += prompt_tokens
        self.totals.output_tokens += completion_tokens
        self.totals.total_tokens += int(total_tokens)
        return prompt_tokens, completion_tokens, int(total_tokens)

    def restore(self, totals: UsageTotals) -> None:
        self.totals = totals.model_copy(deep=True)
