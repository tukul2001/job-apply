"""Pydantic schemas for Agent Orchestration models."""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

from app.models.agent_orchestration import AgentType, AgentStatus, AgentCapability, TaskStatus, TaskPriority, MessageType


class RegisteredAgentBase(BaseModel):
    agent_id: str
    agent_type: AgentType
    name: str
    description: Optional[str] = None
    capabilities: List[AgentCapability]
    required_capabilities: Optional[List[AgentCapability]] = None
    supported_task_types: List[str]
    config: Optional[Dict[str, Any]] = None
    max_concurrent_tasks: int = 1
    timeout_seconds: int = 300
    retry_policy: Optional[Dict[str, Any]] = None
    preferred_model: Optional[str] = None
    fallback_models: Optional[List[str]] = None
    model_parameters: Optional[Dict[str, Any]] = None
    deployment_mode: str = "local"
    endpoint_url: Optional[str] = None
    version: str = "1.0.0"
    tags: Optional[List[str]] = None


class RegisteredAgentCreate(RegisteredAgentBase):
    pass


class RegisteredAgentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    capabilities: Optional[List[AgentCapability]] = None
    required_capabilities: Optional[List[AgentCapability]] = None
    supported_task_types: Optional[List[str]] = None
    config: Optional[Dict[str, Any]] = None
    max_concurrent_tasks: Optional[int] = None
    timeout_seconds: Optional[int] = None
    retry_policy: Optional[Dict[str, Any]] = None
    preferred_model: Optional[str] = None
    fallback_models: Optional[List[str]] = None
    model_parameters: Optional[Dict[str, Any]] = None
    deployment_mode: Optional[str] = None
    endpoint_url: Optional[str] = None
    auth_token_hash: Optional[str] = None
    version: Optional[str] = None
    tags: Optional[List[str]] = None
    status: Optional[AgentStatus] = None


class RegisteredAgentResponse(RegisteredAgentBase):
    id: int
    status: AgentStatus = AgentStatus.REGISTERED
    current_task_count: int = 0
    total_tasks_completed: int = 0
    total_tasks_failed: int = 0
    avg_task_duration_ms: Optional[int] = None
    last_heartbeat_at: Optional[datetime] = None
    last_error: Optional[str] = None
    error_count: int = 0
    created_by: Optional[int] = None
    registered_at: datetime
    updated_at: datetime
    unregistered_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class AgentTaskBase(BaseModel):
    task_type: str
    name: str
    description: Optional[str] = None
    input_data: Dict[str, Any]
    expected_output_schema: Optional[Dict[str, Any]] = None
    requested_agent_type: Optional[AgentType] = None
    required_capabilities: Optional[List[AgentCapability]] = None
    priority: TaskPriority = TaskPriority.NORMAL
    scheduled_at: Optional[datetime] = None
    deadline_at: Optional[datetime] = None
    max_retries: int = 3
    depends_on_task_ids: Optional[List[int]] = None
    context_id: Optional[str] = None
    correlation_id: Optional[str] = None
    created_by: Optional[int] = None
    created_by_agent_id: Optional[int] = None
    tags: Optional[List[str]] = None


class AgentTaskCreate(AgentTaskBase):
    pass


class AgentTaskUpdate(BaseModel):
    assigned_agent_id: Optional[int] = None
    status: Optional[TaskStatus] = None
    output_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    priority: Optional[TaskPriority] = None
    retry_count: Optional[int] = None
    max_retries: Optional[int] = None


class AgentTaskResponse(AgentTaskBase):
    id: int
    task_id: str
    assigned_agent_id: Optional[int] = None
    status: TaskStatus = TaskStatus.PENDING
    output_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    error_details: Optional[Dict[str, Any]] = None
    retry_count: int = 0
    queued_at: Optional[datetime] = None
    assigned_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    parent_task_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AgentMessageBase(BaseModel):
    from_agent_id: Optional[int] = None
    to_agent_id: Optional[int] = None
    broadcast: bool = False
    message_type: MessageType
    payload: Dict[str, Any]
    correlation_id: Optional[str] = None
    reply_to_message_id: Optional[str] = None
    expires_at: Optional[datetime] = None


class AgentMessageCreate(AgentMessageBase):
    pass


class AgentMessageResponse(AgentMessageBase):
    id: int
    message_id: str
    delivered: bool = False
    delivered_at: Optional[datetime] = None
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None
    delivery_attempts: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


class SharedContextBase(BaseModel):
    context_id: str
    owner_agent_id: Optional[int] = None
    created_by_user_id: Optional[int] = None
    data: Dict[str, Any]
    schema_definition: Optional[Dict[str, Any]] = None
    read_access_agent_ids: Optional[List[int]] = None
    write_access_agent_ids: Optional[List[int]] = None
    public_read: bool = False
    public_write: bool = False
    expires_at: Optional[datetime] = None
    auto_cleanup: bool = True
    description: Optional[str] = None
    tags: Optional[List[str]] = None


class SharedContextCreate(SharedContextBase):
    pass


class SharedContextUpdate(BaseModel):
    data: Optional[Dict[str, Any]] = None
    schema_definition: Optional[Dict[str, Any]] = None
    read_access_agent_ids: Optional[List[int]] = None
    write_access_agent_ids: Optional[List[int]] = None
    public_read: Optional[bool] = None
    public_write: Optional[bool] = None
    expires_at: Optional[datetime] = None
    auto_cleanup: Optional[bool] = None


class SharedContextResponse(SharedContextBase):
    id: int
    version: int = 1
    previous_version_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AgentWorkflowBase(BaseModel):
    workflow_id: str
    name: str
    description: Optional[str] = None
    version: str = "1.0.0"
    steps: List[Dict[str, Any]]
    entry_step_ids: Optional[List[str]] = None
    exit_step_ids: Optional[List[str]] = None
    default_priority: TaskPriority = TaskPriority.NORMAL
    timeout_seconds: int = 3600
    max_parallel_steps: int = 5
    trigger_type: Optional[str] = None
    trigger_config: Optional[Dict[str, Any]] = None
    is_system: bool = False


class AgentWorkflowCreate(AgentWorkflowBase):
    pass


class AgentWorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    steps: Optional[List[Dict[str, Any]]] = None
    entry_step_ids: Optional[List[str]] = None
    exit_step_ids: Optional[List[str]] = None
    default_priority: Optional[TaskPriority] = None
    timeout_seconds: Optional[int] = None
    max_parallel_steps: Optional[int] = None
    trigger_type: Optional[str] = None
    trigger_config: Optional[Dict[str, Any]] = None
    active: Optional[bool] = None


class AgentWorkflowResponse(AgentWorkflowBase):
    id: int
    active: bool = True
    total_executions: int = 0
    successful_executions: int = 0
    failed_executions: int = 0
    avg_duration_ms: Optional[int] = None
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class WorkflowExecutionBase(BaseModel):
    workflow_id: int
    input_data: Optional[Dict[str, Any]] = None
    triggered_by: Optional[str] = None
    trigger_data: Optional[Dict[str, Any]] = None


class WorkflowExecutionCreate(WorkflowExecutionBase):
    pass


class WorkflowExecutionUpdate(BaseModel):
    status: Optional[str] = None
    current_step_ids: Optional[List[str]] = None
    completed_step_ids: Optional[List[str]] = None
    failed_step_ids: Optional[List[str]] = None
    output_data: Optional[Dict[str, Any]] = None
    shared_context_id: Optional[int] = None
    error_message: Optional[str] = None
    error_step_id: Optional[str] = None
    retry_count: Optional[int] = None


class WorkflowExecutionResponse(WorkflowExecutionBase):
    id: int
    execution_id: str
    status: str = "pending"
    current_step_ids: Optional[List[str]] = None
    completed_step_ids: Optional[List[str]] = None
    failed_step_ids: Optional[List[str]] = None
    output_data: Optional[Dict[str, Any]] = None
    shared_context_id: Optional[int] = None
    error_message: Optional[str] = None
    error_step_id: Optional[str] = None
    retry_count: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AgentMetricBase(BaseModel):
    agent_id: int
    date: datetime
    tasks_received: int = 0
    tasks_completed: int = 0
    tasks_failed: int = 0
    tasks_retried: int = 0
    total_duration_ms: int = 0
    avg_duration_ms: float = 0.0
    min_duration_ms: Optional[int] = None
    max_duration_ms: Optional[int] = None
    success_rate: float = 0.0
    quality_score: Optional[float] = None
    total_tokens_used: int = 0
    total_api_calls: int = 0
    total_cost_usd: float = 0.0


class AgentMetricResponse(AgentMetricBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True