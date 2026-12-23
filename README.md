# Neon Bot

Neon Bot is a command-line conversational chatbot built with Python. It connects to the Groq API through the OpenAI Python SDK and supports streamed responses, conversation history, rolling conversation summaries, API-usage tracking, and logging.

## Features

- **Streaming responses:** Prints the assistant's response as it is generated.
- **Conversation history:** Sends recent user and assistant messages as context for each request.
- **Conversation summarization:** Every configured number of completed turns, summarizes older exchanges and retains the most recent complete turns.
- **Cumulative summary:** Includes the previous summary when generating an updated one, so important context can carry across summarization cycles.
- **Token-usage tracking:** Records prompt and completion tokens returned by the API, including summarization requests when usage data is provided.
- **Configuration through environment variables:** Keeps API credentials and model settings outside the Python source code.
- **Error handling and logging:** Handles common API errors and records application events.

## Requirements

- Python **3.10 or newer**
- A Groq API key

Python dependencies are listed in [`requirements.txt`](requirements.txt):

- `openai`
- `python-dotenv`

## Installation

1. Clone the repository and move into the project directory:

   ```bash
   git clone <your-repository-url>
   cd <your-repository-directory>
   ```

2. (Recommended) Create and activate a virtual environment.

   **Windows PowerShell:**

   ```powershell
   py -3.10 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux:**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install the dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```

4. Create a file named `.env` in the project root and add your Groq API key and configuration:

   ```env
   GROQ_API_KEY=your_groq_api_key

   GROQ_MODEL=qwen/qwen3.8-27b
   GROQ_BASE_URL=https://api.groq.com/openai/v1

   SUMMARIZE_EVERY_N_TURNS=5
   KEEP_RECENT_TURNS=2

   INPUT_COST_PER_MILLION=
   OUTPUT_COST_PER_MILLION=
   ```

   Replace `your_groq_api_key` with your own key. The model value above is the project's default; change `GROQ_MODEL` to a model currently available to your Groq account when needed.

   The cost variables are optional. Leave them empty to disable cost estimation, or set them to the model's current input and output price per one million tokens, respectively.

## Run

Run the chatbot from the project directory:

```bash
python chat_bot.py
```

Enter a message at the prompt to chat. Enter `q` to end the session and display the usage report. You can also use `Ctrl+C` to interrupt the session.

## Configuration

| Variable | Required | Default | Description |
|---|---:|---|---|
| `GROQ_API_KEY` | Yes | — | API key used to authenticate with Groq. |
| `GROQ_MODEL` | No | `qwen/qwen3.8-27b` | Model identifier sent with chat-completion requests. |
| `GROQ_BASE_URL` | No | `https://api.groq.com/openai/v1` | Groq's OpenAI-compatible API endpoint. |
| `SUMMARIZE_EVERY_N_TURNS` | No | `5` | Number of completed user-assistant turns between summarization checks. |
| `KEEP_RECENT_TURNS` | No | `2` | Number of latest complete turns retained in the message history after successful summarization. |
| `INPUT_COST_PER_MILLION` | No | Unset | Input-token price per one million tokens, used only for the estimated cost report. |
| `OUTPUT_COST_PER_MILLION` | No | Unset | Output-token price per one million tokens, used only for the estimated cost report. |

The summarization settings must be positive integers. Cost values, when provided, must be non-negative numbers.

## How conversation memory works

Neon Bot maintains two separate pieces of conversation context:

1. **Recent message history** — complete user-assistant exchanges that are sent directly to the model.
2. **Conversation summary** — a concise summary of older exchanges, included in the system context for later requests.

When the completed-turn count reaches the configured summarization interval, the chatbot groups its stored messages into user-assistant pairs. It sends the older pairs to the model to produce an updated summary and keeps the configured number of recent pairs.

The existing summary is included when creating the next summary, allowing information from earlier summarization cycles to be carried forward. The stored history is replaced only after a non-empty summary is successfully returned. If summarization fails, the existing message history is preserved.

This is **in-memory session memory**, not persistent storage. Conversation history and summaries are lost when the program exits.

## Token usage and cost estimate

The chatbot requests usage information in the final streaming chunk and adds returned prompt and completion token counts to its session totals. Usage from summarization requests is also recorded when the provider returns it.

Some providers or failed requests may not return usage information, so the report can be incomplete. The cost estimate is displayed only when both cost variables are configured. Verify current model pricing with the provider before relying on the estimate.

## Project structure

A minimal project layout is:

```text
neon_bot/
├── chat_bot.py
├── requirements.txt
├── README.md
├── .env
└── .gitignore
```

## Security

Do not commit `.env` or publish your API key. Add the following entries to `.gitignore`:

```gitignore
.env
.venv/
venv/
__pycache__/
*.py[cod]
```

If an API key is accidentally committed or exposed, revoke it through the provider and create a replacement. Removing it from the latest commit alone does not make an exposed key safe.

## Current limitations

- Memory is not saved between application runs.
- Summarization is triggered by completed-turn count, not by actual context-window usage.
- Token tracking depends on usage data returned by the API provider.
- The default model identifier may need to be changed if the model is unavailable to your account.

## Possible next improvements

- Trigger summarization using token thresholds rather than a fixed turn interval.
- Persist summaries and conversation history between sessions.
- Add automated tests for message grouping, summarization, and error handling.
- Separate the API client, conversation memory, and usage reporting into dedicated modules as the project grows.
