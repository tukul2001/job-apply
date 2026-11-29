"""In-memory agent registry — CRUD over known agents plus discovery."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.agents.base import BaseAgent, AgentState
from app.agents.message_bus import MessageBus

logger = logging.getLogger(__name__)


class RegistryEntry:
    """Row in the in-memory agent registry."""

    def __init__(
        self,
        agent_id: str,
        db_agent_id: Optional[int],
        agent: BaseAgent,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.agent_id = agent_id
        self.db_agent_id = db_agent_id
        self.agent = agent
        self.metadata = metadata or {}
        self.registered_at = datetime.now(timezone.utc)
        self.last_heartbeat: Optional[datetime] = None

    def update_heartbeat(self) -> None:
        self.last_heartbeat = datetime.now(timezone.utc)

    def info(self) -> Dict[str, Any]:
        base = self.agent.get_info()
        base["db_agent_id"] = self.db_agent_id
        base["registered_at"] = self.registered_at.isoformat()
        base["metadata"] = self.metadata
        if self.last_heartbeat:
            base["last_heartbeat"] = self.last_heartbeat.isoformat()
        return base


class AgentRegistry:
    """Thread-safe registry mapping agent_id → BaseAgent."""

    def __init__(self, message_bus: MessageBus) -> None:
        self._bus = message_bus
        self._entries: Dict[str, RegistryEntry] = {}

    # ── Registration ──────────────────────────────────────────────────

    def register(self, agent: BaseAgent, db_agent_id: Optional[int] = None, metadata: Optional[Dict] = None) -> RegistryEntry:
        entry = RegistryEntry(agent.agent_id, db_agent_id, agent, metadata)
        self._entries[agent.agent_id] = entry
        logger.info(f"Registered agent '{agent.agent_id}' ({agent.name}, type={entry.metadata.get('type', '?')})")
        return entry

    def unregister(self, agent_id: str) -> Optional[RegistryEntry]:
        entry = self._entries.pop(agent_id, None)
        if entry and entry.agent.state != AgentState.STOPPED:
            asyncio.create_task(entry.agent.stop())
        return entry

    # ── Lookup ────────────────────────────────────────────────────────

    def get(self, agent_id: str) -> Optional[RegistryEntry]:
        return self._entries.get(agent_id)

    def get_by_db_id(self, db_agent_id: int) -> Optional[RegistryEntry]:
        for entry in self._entries.values():
            if entry.db_agent_id == db_agent_id:
                return entry
        return None

    def list_all(self) -> List[Dict[str, Any]]:
        return [e.info() for e in self._entries.values()]

    # ── Discovery ─────────────────────────────────────────────────────

    def find_agents(
        self,
        task_type: Optional[str] = None,
        capability: Optional[str] = None,
        status: Optional[AgentState] = None,
        exclude_stopped: bool = True,
    ) -> List[RegistryEntry]:
        results = list(self._entries.values())
        if task_type:
            results = [e for e in results if task_type in e.agent.supported_task_types]
        if capability:
            results = [e for e in results if capability in e.agent.capabilities]
        if status:
            results = [e for e in results if e.agent.state == status]
        if exclude_stopped:
            results = [e for e in results if e.agent.state != AgentState.STOPPED]
        return results

    def pick_best(
        self,
        task_type: str,
        required_capabilities: Optional[List[str]] = None,
        min_load: int = 1,
    ) -> Optional[RegistryEntry]:
        """Return the least-loaded capable agent for the given task."""
        candidates = self.find_agents(task_type, status=None, exclude_stopped=False)
        if required_capabilities:
            req_set = set(required_capabilities)
            candidates = [e for e in candidates if req_set.issubset(set(e.agent.capabilities))]
        # Sort by active task count ascending
        candidates.sort(key=lambda e: len(e.agent._active_tasks))
        eligible = [e for e in candidates if len(e.agent._active_tasks) < e.agent.max_concurrent_tasks - min_load + 1]
        return eligible[0] if eligible else (candidates[0] if candidates else None)

    # ── Health ─────────────────────────────────────────────────────────

    async def heartbeat_all(self) -> Dict[str, Dict[str, Any]]:
        results = {}
        for entry in list(self._entries.values()):
            if entry.agent.state in (AgentState.RUNNING, AgentState.BUSY, AgentState.IDLE):
                try:
                    hb = await entry.agent.heartbeat()
                    entry.update_heartbeat()
                    results[entry.agent_id] = hb
                except Exception as exc:
                    logger.error(f"Heartbeat failed for {entry.agent_id}: {exc}")
                    results[entry.agent_id] = {"error": str(exc)}
        return results
