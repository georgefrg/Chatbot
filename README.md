# Neon Bot

Neon Bot is a command-line chatbot for Groq's OpenAI-compatible API. It streams
responses, validates configuration and persisted state with Pydantic, summarizes
conversation context at token thresholds, and tracks API usage.

## Features

- Streamed assistant responses.
- Rolling summaries of older complete user-assistant turns.
- Summarization triggered by provider-reported prompt usage or a character-based
  estimate when usage is unavailable.
- Persistent summaries, message history, usage totals, and completed-turn count.
- Atomic JSON persistence with Pydantic validation on restore.
- Separate API client, memory, usage, configuration, and CLI modules.
- Common API error handling and logging.
- Optional estimated API cost reporting.

## Requirements

- Python 3.10 or newer
- A Groq API key

Dependencies:

- `openai`
- `python-dotenv`
- `pydantic`
- `pytest`

## Installation

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create `.env` in the project root:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
GROQ_BASE_URL=https://api.groq.com/openai/v1

SUMMARIZE_THRESHOLD_TOKENS=4000
KEEP_RECENT_TURNS=2
MEMORY_FILE=neon_bot_history.json

INPUT_COST_PER_MILLION=1.12
OUTPUT_COST_PER_MILLION=1.12
```

The model identifier is account/provider dependent. Change `GROQ_MODEL` if the
default is unavailable.

## Run

```powershell
python chat_bot.py
```

Enter text to chat. Enter `q` or press `Ctrl+C` to stop and print the report.

## Landing page

Open the model showcase and real chat backend in a local browser:

```powershell
python app.py
```

Then visit `http://localhost:8080`. The showcase sends messages to the real
Groq-backed chatbot through `/api/chat`. Run `python chat_bot.py` to use the
same chatbot in the terminal.

## Configuration

| Variable                     | Required | Default                          | Description                                                 |
| ---------------------------- | -------: | -------------------------------- | ----------------------------------------------------------- |
| `GROQ_API_KEY`               |      Yes | —                                | Groq API key.                                               |
| `GROQ_MODEL`                 |       No | `openai/gpt-oss-20b`             | Chat-completion model identifier.                           |
| `GROQ_BASE_URL`              |       No | `https://api.groq.com/openai/v1` | OpenAI-compatible API base URL.                             |
| `SUMMARIZE_THRESHOLD_TOKENS` |       No | `4000`                           | Prompt/context token threshold that triggers summarization. |
| `KEEP_RECENT_TURNS`          |       No | `2`                              | Complete turns kept after successful summarization.         |
| `MEMORY_FILE`                |       No | `neon_bot_history.json`          | Persistent state file.                                      |
| `INPUT_COST_PER_MILLION`     |       No | Unset                            | Input-token price per million tokens.                       |
| `OUTPUT_COST_PER_MILLION`    |       No | Unset                            | Output-token price per million tokens.                      |

Configuration values are Pydantic-validated. Threshold and turn settings must be
positive integers; cost values must be non-negative numbers.

## Conversation memory

The project stores two context forms:

1. Recent complete user-assistant turns in memory.
2. A cumulative summary of older turns.

After a successful turn, Neon Bot uses provider-reported prompt tokens as the
context size. If the provider omits usage, it uses a character-based estimate.
When the value reaches `SUMMARIZE_THRESHOLD_TOKENS`, older turns are summarized
and only `KEEP_RECENT_TURNS` remain in raw history.

Summarization is persisted only after a non-empty summary is returned. A failed
request or empty response leaves the original history intact.

## Persistence

The JSON memory file contains the summary, complete message pairs, usage totals,
turn count, and context estimates. It is loaded on startup and updated after
turns and successful summaries. Corrupt or schema-invalid files are logged and
ignored rather than crashing the application.

Do not share or commit this file if conversations may contain sensitive data.

## Token usage

Prompt, completion, and total usage are accumulated when returned by the API.
This includes summarization requests. Providers may omit usage, especially when
they do not support usage in streaming responses. Cost estimation is shown only
when both price variables are configured.

## Tests

```powershell
python -m pytest
```

Tests cover Pydantic validation, message grouping, persistence, token thresholds,
usage reporting, and summarization behavior.

## Project structure

```text
chat_bot.py          CLI entry point
neon_bot/
  api_client.py      OpenAI-compatible API calls
  chatbot.py         Application orchestration
  config.py          Environment loading and Pydantic validation
  memory.py          Conversation grouping and JSON persistence
  models.py          Pydantic data models
  usage.py           Session usage aggregation
tests/
.env
requirements.txt
README.md
```

## Security

Never commit `.env`, `neon_bot_history.json`, or API keys. A recommended
`.gitignore` contains:

```gitignore
.env
neon_bot_history.json
.venv/
venv/
__pycache__/
.pytest_cache/
*.py[cod]
```

## Version history

See [CHANGELOG.md](CHANGELOG.md) for a summary of changes, fixes, and additions
in every release.
