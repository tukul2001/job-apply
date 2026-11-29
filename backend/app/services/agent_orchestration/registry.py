"""Global orchestration singletons - separate module to avoid circular imports."""
from app.agents.message_bus import MessageBus
from app.agents.registry import AgentRegistry

# Global orchestration singletons
_message_bus = MessageBus()
_agent_registry = AgentRegistry(_message_bus)


def get_message_bus() -> MessageBus:
    return _message_bus


def get_registry() -> AgentRegistry:
    return _agent_registry