# Agent Catalog

## Defined Agent Roles
- **EngineeringManagerAgent**: Oversees task distribution and project health.
- **JobDiscoveryAgent**: Handles aggregation and ingestion of job data.
- **AnalysisAgent**: Analyzes JDs and matches candidates.
- **CareerAssistantAgent**: Central interface for user interaction — answers ONLY from data the platform actually holds (profile, resumes, jobs, JD analyses, match scores, applications, interview sessions, browser runs). Deterministic by default; LLM path receives the same DB digest fenced as untrusted content.
- **AutomationAgent**: Manages Playwright browser tasks — fill-only, human-approved, never submits.
- **InterviewPrepAgent**: Generates practice questions grounded in real JD skills (technical) and soft-skill signals (behavioral); coaches answers from candidate facts only; records readiness scores from real match data.
- **AnalyticsAgent**: Computes live aggregates from real DB rows — pipeline stats, match distributions, skill coverage, timeline events. Never generates fake statistics.

*More agents to be added based on roadmap implementation.*
