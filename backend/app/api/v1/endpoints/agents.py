"""API endpoints for agent orchestration."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import User
from app.schemas.agent_orchestration import (
    AgentTaskResponse,
    AgentTaskCreate,
    AgentTaskUpdate,
    SharedContextResponse,
    SharedContextCreate,
    SharedContextUpdate,
    AgentWorkflowResponse,
    WorkflowExecutionResponse,
)
from app.services.auth.service import get_current_user
from app.services.agent_orchestration.service import OrchestratorService, TaskFailed
from app.services.agent_orchestration.registry import get_registry, get_message_bus

router = APIRouter(prefix="/orchestration", tags=["orchestration"])


def get_orchestrator(db: Session = Depends(get_db)):
    """Get orchestrator service instance — uses module-level singletons."""
    registry = get_registry()
    message_bus = get_message_bus()
    return OrchestratorService(db, registry, message_bus)


# ── Agent endpoints ─────────────────────────────────────────────────

@router.get("/agents")
def list_agents(orch: OrchestratorService = Depends(get_orchestrator)):
    return orch.list_agents()


@router.get("/agents/{agent_id}")
def get_agent(agent_id: str, orch: OrchestratorService = Depends(get_orchestrator)):
    result = orch.get_agent(agent_id)
    if not result:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    return result


@router.post("/agents/{agent_id}/heartbeat")
async def agent_heartbeat(
    agent_id: str,
    orch: OrchestratorService = Depends(get_orchestrator),
):
    return await orch.heartbeat_agent(agent_id)


# ── Task endpoints ──────────────────────────────────────────────────

@router.get("/tasks", response_model=list[AgentTaskResponse])
def list_tasks(
    status: str | None = Query(default=None),
    agent_id: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    orch: OrchestratorService = Depends(get_orchestrator),
):
    return orch.list_tasks(status=status, agent_id=agent_id, limit=limit, offset=offset)


@router.get("/tasks/{task_id}", response_model=AgentTaskResponse)
def get_task(
    task_id: int,
    orch: OrchestratorService = Depends(get_orchestrator),
):
    task = orch.get_task(task_id)
    if not task:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/tasks", response_model=AgentTaskResponse, status_code=201)
def create_task(
    payload: AgentTaskCreate,
    user: User = Depends(get_current_user),
    orch: OrchestratorService = Depends(get_orchestrator),
):
    task = orch.create_task(payload, user_id=user.id)
    return task


@router.put("/tasks/{task_id}", response_model=AgentTaskResponse)
def update_task(
    task_id: int,
    payload: AgentTaskUpdate,
    orch: OrchestratorService = Depends(get_orchestrator),
):
    task = orch.update_task(task_id, payload)
    if not task:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/tasks/{task_id}/dispatch")
async def dispatch_task(
    task_id: int,
    orch: OrchestratorService = Depends(get_orchestrator),
):
    result = await orch.dispatch_task(task_id)
    if "error" in result:
        from fastapi import HTTPException
        raise HTTPException(status_code=400, detail=result["error"])
    return result


# ── Queue stats ─────────────────────────────────────────────────────

@router.get("/queue/stats")
def queue_stats(orch: OrchestratorService = Depends(get_orchestrator)):
    return orch.get_queue_stats()


# ── Shared context endpoints ────────────────────────────────────────

@router.get("/contexts/{context_id}", response_model=SharedContextResponse)
def get_context(
    context_id: str,
    orch: OrchestratorService = Depends(get_orchestrator),
):
    ctx = orch.get_context(context_id)
    if not ctx:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Context not found")
    return ctx


@router.post("/contexts", response_model=SharedContextResponse, status_code=201)
def create_context(
    payload: SharedContextCreate,
    user: User = Depends(get_current_user),
    orch: OrchestratorService = Depends(get_orchestrator),
):
    ctx = orch.create_context(payload, user_id=user.id)
    return ctx


@router.patch("/contexts/{context_id}", response_model=SharedContextResponse)
def update_context(
    context_id: str,
    payload: SharedContextUpdate,
    orch: OrchestratorService = Depends(get_orchestrator),
):
    ctx = orch.update_context(context_id, payload)
    if not ctx:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Context not found")
    return ctx


# ── Message bus endpoints ───────────────────────────────────────────

@router.get("/messages")
def list_messages(
    msg_type: str | None = Query(default=None),
    from_agent: str | None = Query(default=None),
    to_agent: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    orch: OrchestratorService = Depends(get_orchestrator),
):
    results = orch.bus.get_delivered_messages(
        msg_type=msg_type,
        from_agent=from_agent,
        to_agent=to_agent,
        limit=limit,
    )
    return [
        {
            "id": m.id,
            "msg_type": m.msg_type,
            "payload": m.payload,
            "from_agent": m.from_agent,
            "to_agent": m.to_agent,
            "broadcast": m.broadcast,
            "correlation_id": m.correlation_id,
            "delivered_to": list(m.delivered_to),
            "created_at": m.created_at.isoformat(),
        }
        for m in results
    ]


@router.get("/bus/stats")
def bus_stats(orch: OrchestratorService = Depends(get_orchestrator)):
    return orch.bus.stats()
