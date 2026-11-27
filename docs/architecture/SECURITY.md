# Security Policy & Implementation Standards

## 1. Zero-Cloud / Oracle Independence Policy
- **Absolute Rule**: The system source code must contain no hardcoded URLs, IP addresses, tokens, or credentials pointing to Oracle Cloud, FreeLLMAPI gateways, Tailscale tunnels, or remote dev setups.
- **Verification**: Any new integration must read configuration purely from environment variables (`.env` or system environment).

## 2. LLM Provider Credentials
- Credentials are handled backend-only.
- Keys must never be sent to browser storage, saved to client logs, or embedded into static build output.
- All LLM interactions are wrapped in safety boundary prompts to prevent prompt injection from untrusted job descriptions or web text.

## 3. Local Execution Boundary
- By default, the application runs entirely locally using SQLite (`sql_app.db`) and local execution paths.
