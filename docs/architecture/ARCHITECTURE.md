# Architecture Overview

The system follows a modular monolith architecture, ensuring high maintainability and ease of local development.

## Core Components

1. **API Layer (FastAPI):** Handles all communication between the frontend and backend services.
2. **Orchestration Layer:** Manages agent workflow and task-based routing to AI providers.
3. **Provider Layer:** Abstraction for LLM providers (OpenAI, Anthropic, Ollama, etc.).
4. **Data Layer (SQLAlchemy):** Handles local data persistence.
5. **Browser Automation:** Playwright integration for safe browser interactions.

## Security
- Credentials are stored securely on the backend.
- Candidate data is isolated by user.
- External AI interaction requires consent and is configurable.
