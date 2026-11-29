"""Core agent orchestration service — task scheduling, workflow execution, context sharing."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.agent_orchestration import (
    RegisteredAgent as DBRegisteredAgent,
    AgentTask as DBAgentTask,
    SharedContext as DBSharedContext,
    AgentWorkflow as DBAgentWorkflow,
    WorkflowExecution as DBWorkflowExecution,
    TaskStatus,
    TaskPriority,
    AgentStatus,
    MessageType,
)
from app.schemas.agent_orchestration import (
    AgentTaskCreate,
    AgentTaskUpdate,
    SharedContextCreate,
    SharedContextUpdate,
    AgentWorkflowCreate,
    WorkflowExecutionCreate,
)
from app.agents.base import BaseAgent, AgentState
from app.agents.registry import AgentRegistry
from app.agents.message_bus import MessageBus

logger = logging.getLogger(__name__)


class TaskFailed(Exception):
    """Raised when an agent cannot execute a task."""
    pass


class OrchestratorService:
    """Central orchestration service that wires agents, tasks, workflows, and context."""

    def __init__(
        self,
        db: Session,
        registry: AgentRegistry,
        message_bus: MessageBus,
    ) -> None:
        self.db = db
        self.registry = registry
        self.bus = message_bus
        self._running_tasks: Dict[str, asyncio.Task] = {}

    # ── Agent Registration ────────────────────────────────────────────

    def register_agent(
        self,
        agent: BaseAgent,
        *,
        db_agent_id: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        entry = self.registry.register(agent, db_agent_id=db_agent_id, metadata=metadata)
        return entry.info()

    def unregister_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        entry = self.registry.unregister(agent_id)
        return entry.info() if entry else None

    def list_agents(self) -> List[Dict[str, Any]]:
        return self.registry.list_all()

    def get_agent(self, agent_id: str) -> Optional[Dict[str, Any]]:
        entry = self.registry.get(agent_id)
        return entry.info() if entry else None

    async def heartbeat_agent(self, agent_id: str) -> Dict[str, Any]:
        entry = self.registry.get(agent_id)
        if not entry:
            return {"error": f"Agent {agent_id} not found"}
        hb = await entry.agent.heartbeat()
        return hb

    # ── Task Management ───────────────────────────────────────────────

    async def create_task(self, payload: AgentTaskCreate, user_id: Optional[int] = None) -> DBAgentTask:
        task_id = str(uuid.uuid4())
        task = DBAgentTask(
            task_id=task_id,
            task_type=payload.task_type,
            name=payload.name,
            description=payload.description,
            input_data=payload.input_data,
            expected_output_schema=payload.expected_output_schema,
            requested_agent_type=payload.requested_agent_type,
            required_capabilities=[c.value for c in (payload.required_capabilities or [])],
            priority=payload.priority,
            scheduled_at=payload.scheduled_at,
            deadline_at=payload.deadline_at,
            max_retries=payload.max_retries,
            depends_on_task_ids=payload.depends_on_task_ids,
            context_id=payload.context_id,
            correlation_id=payload.correlation_id,
            created_by=user_id,
            tags=list(payload.tags or []),
            status=TaskStatus.PENDING,
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)

        # Emit event to message bus
        await self.bus.publish("task.created", {
            "task_id": task_id,
            "task_type": task.task_type,
            "priority": task.priority.value,
        })
        return task

    def get_task(self, task_id: int) -> Optional[DBAgentTask]:
        return self.db.query(DBAgentTask).filter(DBAgentTask.id == task_id).first()

    def get_task_by_uuid(self, task_uuid: str) -> Optional[DBAgentTask]:
        return self.db.query(DBAgentTask).filter(DBAgentTask.task_id == task_uuid).first()

    def list_tasks(
        self,
        *,
        status: Optional[str] = None,
        agent_id: Optional[int] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[DBAgentTask]:
        query = self.db.query(DBAgentTask)
        if status:
            query = query.filter(DBAgentTask.status == status)
        if agent_id:
            query = query.filter(DBAgentTask.assigned_agent_id == agent_id)
        return query.order_by(DBAgentTask.created_at.desc()).offset(offset).limit(limit).all()

    def update_task(self, task_id: int, payload: AgentTaskUpdate) -> Optional[DBAgentTask]:
        task = self.get_task(task_id)
        if not task:
            return None
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(task, field, value)
        self.db.commit()
        self.db.refresh(task)
        return task

    async def dispatch_task(self, task_id: int) -> Dict[str, Any]:
        """Find a suitable agent and dispatch the task."""
        task = self.get_task(task_id)
        if not task:
            return {"error": f"Task {task_id} not found"}
        if task.status != TaskStatus.PENDING:
            return {"error": f"Task {task_id} is {task.status.value}, not PENDING"}

        # Find best agent
        entry = self.registry.pick_best(
            task.task_type,
            task.required_capabilities,
        )
        if not entry:
            task.status = TaskStatus.FAILED
            task.error_message = "No available agent matches this task"
            self.db.commit()
            return {"error": "No capable agent found"}

        task.status = TaskStatus.ASSIGNED
        task.assigned_agent_id = entry.db_agent_id
        task.queued_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(task)

        # Publish assignment event
        await self.bus.publish("task.assigned", {
            "task_id": task.task_id,
            "agent_id": entry.agent_id,
        })

        # Run in background
        asyncio_task = asyncio.create_task(self._run_task(task, entry))
        self._running_tasks[task_id] = asyncio_task
        return {"task_id": task.task_id, "agent_id": entry.agent_id}

    async def _run_task(self, task: DBAgentTask, entry: Any) -> None:
        """Execute the task on the assigned agent."""
        start_time = datetime.now(timezone.utc)
        try:
            task.status = TaskStatus.RUNNING
            task.started_at = start_time
            self.db.commit()

            result = await entry.agent.execute_task(
                task_id=task.task_id,
                task_type=task.task_type,
                input_data=task.input_data,
                context={"context_id": task.context_id} if task.context_id else None,
            )

            end_time = datetime.now(timezone.utc)
            duration_ms = int((end_time - start_time).total_seconds() * 1000)

            task.status = TaskStatus.COMPLETED
            task.output_data = result.get("output")
            task.completed_at = end_time
            task.duration_ms = duration_ms
            self.db.commit()

            await self.bus.publish("task.completed", {
                "task_id": task.task_id,
                "duration_ms": duration_ms,
            })

        except Exception as exc:
            logger.error(f"Task {task.task_id} failed: {exc}", exc_info=True)
            task.status = TaskStatus.FAILED
            task.error_message = str(exc)
            task.completed_at = datetime.now(timezone.utc)
            self.db.commit()

            await self.bus.publish("task.failed", {
                "task_id": task.task_id,
                "error": str(exc),
            })

        finally:
            self._running_tasks.pop(task.id, None)

    # ── Shared Context ────────────────────────────────────────────────

    def create_context(self, payload: SharedContextCreate, user_id: Optional[int] = None) -> DBSharedContext:
        context = DBSharedContext(
            context_id=str(uuid.uuid4()),
            owner_agent_id=payload.owner_agent_id,
            created_by_user_id=user_id,
            data=payload.data,
            schema=payload.schema_definition,
            read_access_agent_ids=payload.read_access_agent_ids,
            write_access_agent_ids=payload.write_access_agent_ids,
            public_read=payload.public_read,
            public_write=payload.public_write,
            expires_at=payload.expires_at,
            auto_cleanup=payload.auto_cleanup,
            description=payload.description,
            tags=list(payload.tags or []),
        )
        self.db.add(context)
        self.db.commit()
        self.db.refresh(context)
        return context

    def get_context(self, context_id: str) -> Optional[DBSharedContext]:
        return self.db.query(DBSharedContext).filter(DBSharedContext.context_id == context_id).first()

    def update_context(self, context_id: str, payload: SharedContextUpdate) -> Optional[DBSharedContext]:
        ctx = self.get_context(context_id)
        if not ctx:
            return None
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(ctx, field, value)
        ctx.version += 1
        self.db.commit()
        self.db.refresh(ctx)
        return ctx

    # ── Workflow Execution ────────────────────────────────────────────

    def run_workflow(
        self,
        workflow: DBAgentWorkflow,
        input_data: Optional[Dict[str, Any]] = None,
        triggered_by: Optional[str] = None,
        trigger_data: Optional[Dict[str, Any]] = None,
    ) -> DBWorkflowExecution:
        execution_id = str(uuid.uuid4())
        execution = DBWorkflowExecution(
            execution_id=execution_id,
            workflow_id=workflow.id,
            input_data=input_data,
            triggered_by=triggered_by,
            trigger_data=trigger_data,
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(execution)
        self.db.commit()
        self.db.refresh(execution)

        asyncio.create_task(self._execute_workflow_steps(workflow, execution))
        return execution

    async def _execute_workflow_steps(
        self,
        workflow: DBAgentWorkflow,
        execution: DBWorkflowExecution,
    ) -> None:
        """Sequentially execute workflow steps, respecting dependencies."""
        steps = workflow.steps
        completed: List[str] = []
        failed_steps: List[str] = []
        context_data: Dict[str, Any] = {}

        try:
            for step in steps:
                step_id = step["step_id"]
                if step_id in completed or step_id in failed_steps:
                    continue

                # Check dependencies
                deps = step.get("depends_on", [])
                if any(d in failed_steps for d in deps):
                    failed_steps.append(step_id)
                    continue

                # Execute step
                agent_type = step.get("agent_type")
                task_type = step.get("task_type")
                task_input = step.get("input_mapping", {})
                if "{output}" in str(task_input):
                    # Simple output substitution from previous steps
                    for prev_step_id, key in task_input.items():
                        if isinstance(prev_step_id, str) and prev_step_id in context_data:
                            if isinstance(context_data[prev_step_id], dict):
                                task_input[key] = context_data[prev_step_id].get(key, task_input.get(key))
                            else:
                                task_input[key] = context_data[prev_step_id]

                # Create and dispatch sub-task
                task_payload = AgentTaskCreate(
                    task_type=task_type,
                    name=f"{workflow.name} → {step_id}",
                    input_data=task_input,
                    priority=getattr(workflow, 'default_priority', TaskPriority.NORMAL),
                    context_id=execution.shared_context_id,
                    correlation_id=execution.execution_id,
                )
                task = self.create_task(task_payload, user_id=None)
                dispatch_result = await self.dispatch_task(task.id)

                if "error" in dispatch_result:
                    failed_steps.append(step_id)
                    continue

                completed.append(step_id)
                # Store output for next steps
                # In production, would poll for completion; simplified here
                context_data[step_id] = {"status": "completed"}

        except Exception as exc:
            execution.status = "failed"
            execution.error_message = str(exc)
            execution.failed_step_id = execution.error_step_id
            self.db.commit()
            return

        execution.status = "completed"
        execution.completed_step_ids = completed
        execution.failed_step_ids = failed_steps
        execution.output_data = context_data
        execution.completed_at = datetime.now(timezone.utc)
        execution.duration_ms = int(
            (execution.completed_at - execution.started_at).total_seconds() * 1000
        )
        workflow.total_executions += 1
        workflow.successful_executions += 1
        self.db.commit()

    # ── Utility ───────────────────────────────────────────────────────

    def get_queue_stats(self) -> Dict[str, int]:
        statuses = [s.value for s in TaskStatus]
        stats: Dict[str, int] = {}
        for s in statuses:
            count = self.db.query(DBAgentTask).filter(DBAgentTask.status == s).count()
            stats[s] = count
        return stats
