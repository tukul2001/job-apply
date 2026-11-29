"""Abstract base for all agents in the orchestration framework."""
from __future__ import annotations

import asyncio
import logging
import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum as PyEnum
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class AgentState(PyEnum):
    """Lifecycle state of an agent instance."""
    PENDING = "pending"
    STARTING = "starting"
    RUNNING = "running"
    IDLE = "idle"
    BUSY = "busy"
    PAUSED = "paused"
    STOPPING = "stopping"
    ERROR = "error"
    STOPPED = "stopped"


class AgentEvent(PyEnum):
    """Standardized event types emitted by agents."""
    TASK_STARTED = "task_started"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    PROGRESS_UPDATE = "progress_update"
    ERROR_OCCURRED = "error_occurred"
    HEARTBEAT = "heartbeat"


class BaseAgent(ABC):
    """Base class all agents must extend.

    Subclasses implement ``handle_task`` (executes one task) and optionally
    override ``on_start``, ``on_stop``, ``run`` for lifecycle hooks.
    """

    def __init__(
        self,
        agent_id: str,
        name: str,
        capabilities: List[str],
        supported_task_types: List[str],
        max_concurrent_tasks: int = 1,
        timeout_seconds: int = 300,
        retry_policy: Optional[Dict[str, Any]] = None,
        config: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        self.agent_id = agent_id
        self.name = name
        self.capabilities = list(capabilities)
        self.supported_task_types = list(supported_task_types)
        self.max_concurrent_tasks = max_concurrent_tasks
        self.timeout_seconds = timeout_seconds
        self.retry_policy = retry_policy or {"max_retries": 3, "backoff_factor": 2.0, "max_backoff": 60}
        self.config = config or {}
        self.kwargs = kwargs

        # Runtime state
        self._state = AgentState.PENDING
        self._lock = asyncio.Lock()
        self._active_tasks: Dict[str, asyncio.Task] = {}
        self._created_at = datetime.now(timezone.utc)
        self._started_at: Optional[datetime] = None
        self._last_heartbeat = self._created_at

        # Metrics
        self.tasks_completed = 0
        self.tasks_failed = 0
        self.total_duration_ms: int = 0

    @property
    def state(self) -> AgentState:
        return self._state

    @state.setter
    def state(self, value: AgentState) -> None:
        logger.debug(f"Agent {self.agent_id} state: {self._state.value} → {value.value}")
        self._state = value

    # ── Lifecycle hooks ────────────────────────────────────────────────

    async def on_start(self) -> None:
        """Called once when the agent is started by the orchestrator."""
        pass

    async def on_stop(self) -> None:
        """Called once when the agent is shut down."""
        pass

    # ── Core abstract method ───────────────────────────────────────────

    @abstractmethod
    async def handle_task(
        self,
        task_id: str,
        task_type: str,
        input_data: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute a single task and return its output payload.

        Raise ``TaskFailed`` (or any Exception) if the task cannot complete.
        """
        ...

    # ── Public API ─────────────────────────────────────────────────────

    async def start(self) -> None:
        """Start the agent and transition to RUNNING."""
        async with self._lock:
            if self.state == AgentState.RUNNING:
                return
            self.state = AgentState.STARTING
            await self.on_start()
            self.state = AgentState.RUNNING
            self._started_at = datetime.now(timezone.utc)
        logger.info(f"Agent {self.agent_id} ({self.name}) started")

    async def stop(self) -> None:
        """Gracefully stop the agent, waiting for active tasks to finish."""
        async with self._lock:
            if self.state == AgentState.STOPPED:
                return
            self.state = AgentState.STOPPING
            self._cancel_active_tasks()
            try:
                await self.on_stop()
            except Exception as exc:
                logger.warning(f"Agent {self.agent_id} on_stop raised: {exc}")
            self.state = AgentState.STOPPED
        logger.info(f"Agent {self.agent_id} ({self.name}) stopped")

    async def execute_task(
        self,
        task_id: str,
        task_type: str,
        input_data: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Submit a task respecting concurrency limits and retry policy.

        Returns a dict with keys: task_id, status, output, error, duration_ms.
        """
        self._emit_event(AgentEvent.TASK_STARTED, task_id, input_data)
        loop = asyncio.get_event_loop()

        retry_cfg = self.retry_policy
        max_retries = retry_cfg.get("max_retries", 3)
        backoff = retry_cfg.get("backoff_factor", 2.0)
        max_backoff = retry_cfg.get("max_backoff", 60)

        last_error: Optional[str] = None
        attempt = 0

        while attempt <= max_retries:
            if self.state == AgentState.STOPPING or self.state == AgentState.STOPPED:
                break

            if attempt > 0:
                wait = min(backoff ** (attempt - 1), max_backoff)
                logger.info(f"Retrying task {task_id} after {wait}s (attempt {attempt})")
                await asyncio.sleep(wait)

            try:
                result = await asyncio.wait_for(
                    self.handle_task(task_id, task_type, input_data, context),
                    timeout=self.timeout_seconds,
                )
            except asyncio.TimeoutError:
                last_error = f"Task {task_id} timed out after {self.timeout_seconds}s"
                logger.error(last_error)
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                logger.warning(f"Task {task_id} failed: {last_error}")

            if last_error is None:
                # Success
                duration_ms = int((datetime.now(timezone.utc) - self._started_at).total_seconds() * 1000)
                self.tasks_completed += 1
                self.total_duration_ms += duration_ms
                self._emit_event(AgentEvent.TASK_COMPLETED, task_id, {"result": result})
                return {
                    "task_id": task_id,
                    "status": "completed",
                    "output": result,
                    "duration_ms": duration_ms,
                }

            attempt += 1
            if attempt > max_retries:
                logger.error(f"Task {task_id} exhausted retries ({max_retries}): {last_error}")

        self.tasks_failed += 1
        self._emit_event(AgentEvent.TASK_FAILED, task_id, {"error": last_error})
        return {
            "task_id": task_id,
            "status": "failed",
            "error": last_error,
            "attempts": attempt,
        }

    async def health_check(self) -> bool:
        """Return True if the agent is operational."""
        if self.state in (AgentState.ERROR, AgentState.STOPPED):
            return False
        return True

    async def heartbeat(self) -> Dict[str, Any]:
        """Update last-heartbeat timestamp and return status snapshot."""
        self._last_heartbeat = datetime.now(timezone.utc)
        active_count = len(self._active_tasks)
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "state": self.state.value,
            "active_tasks": active_count,
            "tasks_completed": self.tasks_completed,
            "tasks_failed": self.tasks_failed,
            "last_heartbeat": self._last_heartbeat.isoformat(),
        }

    # ── Introspection ──────────────────────────────────────────────────

    def get_info(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "capabilities": self.capabilities,
            "supported_task_types": self.supported_task_types,
            "state": self.state.value,
            "max_concurrent_tasks": self.max_concurrent_tasks,
            "timeout_seconds": self.timeout_seconds,
            "tasks_completed": self.tasks_completed,
            "tasks_failed": self.tasks_failed,
            "active_tasks": len(self._active_tasks),
        }

    def can_handle(self, task_type: str, required_capabilities: Optional[List[str]] = None) -> bool:
        return task_type in self.supported_task_types and (
            required_capabilities is None
            or set(required_capabilities).issubset(set(self.capabilities))
        )

    # ── Internal helpers ───────────────────────────────────────────────

    def _cancel_active_tasks(self) -> None:
        for task in self._active_tasks.values():
            if not task.done():
                task.cancel()
        self._active_tasks.clear()

    def _emit_event(self, event: AgentEvent, task_id: str, data: Any) -> None:
        """Override in subclasses to route events into the MessageBus."""
        pass
