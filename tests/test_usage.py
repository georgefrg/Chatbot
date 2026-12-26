from types import SimpleNamespace

from neon_bot.usage import UsageReporter


def test_usage_reporter_accumulates_api_usage():
    reporter = UsageReporter()
    usage = SimpleNamespace(prompt_tokens=12, completion_tokens=5, total_tokens=17)

    reporter.record(usage)
    reporter.record(SimpleNamespace(prompt_tokens=3, completion_tokens=2, total_tokens=None))

    assert reporter.totals.input_tokens == 15
    assert reporter.totals.output_tokens == 7
    assert reporter.totals.total_tokens == 22
