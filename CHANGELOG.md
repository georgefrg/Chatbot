# Changelog

All notable changes to Neon Bot are documented in this file.

The format follows semantic versioning where practical:

- **Added**: new capabilities
- **Changed**: updates to existing behavior
- **Fixed**: bug fixes
- **Removed**: deleted features or files
- **Security**: security-related improvements

## [1.1.0] - 2026-12-26

### Added

- Persistent JSON conversation history and cumulative summaries.
- Token-threshold summarization instead of fixed completed-turn intervals.
- Pydantic models for configuration, chat requests, messages, usage, and
  persisted conversation state.
- Dedicated API client, memory, usage reporting, and chatbot modules.
- A Flask web API and responsive landing page for the showcase.
- `/api/chat` and `/api/clear` endpoints.
- Provider usage and character-estimate context tracking.
- Prompt-fingerprint validation to prevent stale instructions or history leaks
  between application versions.
- Automated tests for configuration, memory, grouping, persistence, usage,
  summarization, web endpoints, and hallucination safeguards.

### Changed

- Refactored the original single-file implementation into the `neon_bot`
  package.
- Replaced turn-count summarization with configurable context-token thresholds.
- Replaced the showcase's random canned responses with real model responses.
- Replaced the fixed George identity assumption with neutral user addressing.
- Changed the default model to `openai/gpt-oss-20b`, an available Groq model.
- Updated the README with installation, architecture, persistence, testing,
  security, and landing-page instructions.

### Fixed

- Empty model responses no longer appear as blank assistant messages.
- Invalid or blank web chat requests return structured validation errors.
- Provider model and API failures return controlled HTTP error responses.
- Stale persisted conversations are discarded after prompt or schema changes.
- Summarization or API failures preserve the original conversation history.

### Security

- Added `.env` and conversation history files to `.gitignore`.
- Added prompt instructions that discourage guessing and fabricated facts.
- Added request validation and limits for web chat messages.

## [1.0.0] - 2026-12-26

### Added

- Initial Neon Bot command-line chatbot.
- Groq OpenAI-compatible API integration.
- Streaming assistant responses.
- In-memory user-assistant conversation history.
- Turn-interval conversation summarization.
- Prompt and completion token tracking.
- Optional input and output cost estimation.
- Environment-based configuration with `.env`.
- Basic API authentication, connection, timeout, rate-limit, and error handling.
- README documentation for setup and usage.
