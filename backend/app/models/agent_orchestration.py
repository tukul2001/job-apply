"""Agent Orchestration models for multi-agent framework, registration, and communication."""
import enum
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON, Text, Boolean, Float, Enum as SQLEnum, LargeBinary, UniqueConstraint, Index
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class AgentType(str, enum.Enum):
    JOB_DISCOVERY = "job_discovery"
    COMPANY_RESEARCH = "company_research"
    RESUME_TAILORING = "resume_tailoring"
    COVER_LETTER = "cover_letter"
    APPLICATION_AUTOMATION = "application_automation"
    OUTREACH = "outreach"
    INTERVIEW_PREP = "interview_prep"
    CAREER_PLANNING = "career_planning"
    EMAIL_CLASSIFICATION = "email_classification"
    DECISION_ENGINE = "decision_engine"
    KNOWLEDGE_GRAPH = "knowledge_graph"
    AUTONOMOUS_SEARCH = "autonomous_search"
    COPILOT = "copilot"
    ORCHESTRATOR = "orchestrator"
    CUSTOM = "custom"


class AgentStatus(str, enum.Enum):
    REGISTERED = "registered"
    STARTING = "starting"
    RUNNING = "running"
    IDLE = "idle"
    BUSY = "busy"
    ERROR = "error"
    STOPPED = "stopped"
    UNREGISTERED = "unregistered"


class AgentCapability(str, enum.Enum):
    WEB_SCRAPING = "web_scraping"
    BROWSER_AUTOMATION = "browser_automation"
    LLM_REASONING = "llm_reasoning"
    LLM_GENERATION = "llm_generation"
    EMAIL_SENDING = "email_sending"
    EMAIL_READING = "email_reading"
    CALENDAR_ACCESS = "calendar_access"
    DATABASE_READ = "database_read"
    DATABASE_WRITE = "database_write"
    FILE_READ = "file_read"
    FILE_WRITE = "file_write"
    API_CALL = "api_call"
    CODE_EXECUTION = "code_execution"
    DATA_ANALYSIS = "data_analysis"
    VECTOR_SEARCH = "vector_search"
    GRAPH_QUERY = "graph_query"


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    QUEUED = "queued"
    ASSIGNED = "assigned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class TaskPriority(str, enum.Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class MessageType(str, enum.Enum):
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    TASK_PROGRESS = "task_progress"
    TASK_CANCEL = "task_cancel"
    AGENT_REGISTER = "agent_register"
    AGENT_HEARTBEAT = "agent_heartbeat"
    AGENT_STATUS = "agent_status"
    CONTEXT_SHARE = "context_share"
    CONTEXT_REQUEST = "context_request"
    EVENT_NOTIFY = "event_notify"
    BROADCAST = "broadcast"


class RegisteredAgent(Base):
    """Registered agents in the orchestration system."""
    __tablename__ = "registered_agents"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(String, unique=True, index=True, nullable=False)  # Unique agent identifier
    agent_type = Column(SQLEnum(AgentType), nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)

    # Capabilities
    capabilities = Column(JSON, nullable=False)  # List of AgentCapability values
    required_capabilities = Column(JSON, nullable=True)  # Required for task assignment
    supported_task_types = Column(JSON, nullable=False)  # List of task types this agent handles

    # Configuration
    config = Column(JSON, nullable=True)  # Agent-specific configuration
    max_concurrent_tasks = Column(Integer, default=1)
    timeout_seconds = Column(Integer, default=300)
    retry_policy = Column(JSON, nullable=True)  # {max_retries, backoff_factor, max_backoff}

    # Model preferences
    preferred_model = Column(String, nullable=True)
    fallback_models = Column(JSON, nullable=True)
    model_parameters = Column(JSON, nullable=True)  # temperature, max_tokens, etc.

    # Runtime
    status = Column(SQLEnum(AgentStatus), default=AgentStatus.REGISTERED, index=True)
    current_task_count = Column(Integer, default=0)
    total_tasks_completed = Column(Integer, default=0)
    total_tasks_failed = Column(Integer, default=0)
    avg_task_duration_ms = Column(Integer, nullable=True)

    # Health
    last_heartbeat_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(Text, nullable=True)
    error_count = Column(Integer, default=0)

    # Deployment
    deployment_mode = Column(String, default="local")  # local, container, remote
    endpoint_url = Column(String, nullable=True)  # For remote agents
    auth_token_hash = Column(String, nullable=True)  # For remote agent auth

    # Metadata
    version = Column(String, default="1.0.0")
    tags = Column(JSON, nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)

    registered_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    unregistered_at = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index('ix_registered_agent_type_status', 'agent_type', 'status'),
    )


class AgentTask(Base):
    """Tasks assigned to agents for execution."""
    __tablename__ = "agent_tasks"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String, unique=True, index=True, nullable=False)  # UUID for external reference

    # Task definition
    task_type = Column(String, nullable=False, index=True)  # e.g., "scrape_jobs", "tailor_resume"
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    input_data = Column(JSON, nullable=False)  # Task input parameters
    expected_output_schema = Column(JSON, nullable=True)  # Expected output structure

    # Assignment
    assigned_agent_id = Column(Integer, ForeignKey("registered_agents.id"), nullable=True, index=True)
    requested_agent_type = Column(SQLEnum(AgentType), nullable=True, index=True)  # Preferred agent type
    required_capabilities = Column(JSON, nullable=True)  # Required capabilities

    # Priority & Scheduling
    priority = Column(SQLEnum(TaskPriority), default=TaskPriority.NORMAL, index=True)
    scheduled_at = Column(DateTime(timezone=True), nullable=True)  # For scheduled tasks
    deadline_at = Column(DateTime(timezone=True), nullable=True)

    # Execution
    status = Column(SQLEnum(TaskStatus), default=TaskStatus.PENDING, index=True)
    output_data = Column(JSON, nullable=True)  # Task output/result
    error_message = Column(Text, nullable=True)
    error_details = Column(JSON, nullable=True)

    # Retry
    retry_count = Column(Integer, default=0)
    max_retries = Column(Integer, default=3)
    last_retry_at = Column(DateTime(timezone=True), nullable=True)

    # Timing
    queued_at = Column(DateTime(timezone=True), nullable=True)
    assigned_at = Column(DateTime(timezone=True), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)

    # Context & Dependencies
    parent_task_id = Column(Integer, ForeignKey("agent_tasks.id"), nullable=True, index=True)
    depends_on_task_ids = Column(JSON, nullable=True)  # List of task IDs
    context_id = Column(String, nullable=True, index=True)  # Shared context group
    correlation_id = Column(String, nullable=True, index=True)  # For tracing workflows

    # Metadata
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)  # User who initiated
    created_by_agent_id = Column(Integer, ForeignKey("registered_agents.id"), nullable=True)  # Agent that created
    tags = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    assigned_agent = relationship("RegisteredAgent", foreign_keys=[assigned_agent_id], backref="assigned_tasks")
    created_by_agent = relationship("RegisteredAgent", foreign_keys=[created_by_agent_id], backref="created_tasks")
    parent_task = relationship("AgentTask", remote_side=[id], backref="subtasks")

    __table_args__ = (
        Index('ix_agent_task_status_priority', 'status', 'priority'),
        Index('ix_agent_task_correlation', 'correlation_id'),
        Index('ix_agent_task_context', 'context_id'),
    )


class AgentMessage(Base):
    """Messages between agents via message bus."""
    __tablename__ = "agent_messages"

    id = Column(Integer, primary_key=True, index=True)
    message_id = Column(String, unique=True, index=True, nullable=False)  # UUID

    # Routing
    from_agent_id = Column(Integer, ForeignKey("registered_agents.id"), nullable=True, index=True)
    to_agent_id = Column(Integer, ForeignKey("registered_agents.id"), nullable=True, index=True)
    broadcast = Column(Boolean, default=False)  # If true, to_agent_id is ignored

    # Message content
    message_type = Column(SQLEnum(MessageType), nullable=False, index=True)
    payload = Column(JSON, nullable=False)  # Message payload
    correlation_id = Column(String, nullable=True, index=True)  # For request/response correlation
    reply_to_message_id = Column(String, nullable=True, index=True)  # For responses

    # Delivery
    delivered = Column(Boolean, default=False)
    delivered_at = Column(DateTime(timezone=True), nullable=True)
    acknowledged = Column(Boolean, default=False)
    acknowledged_at = Column(DateTime(timezone=True), nullable=True)

    # Retry
    delivery_attempts = Column(Integer, default=0)
    max_delivery_attempts = Column(Integer, default=3)
    last_delivery_attempt_at = Column(DateTime(timezone=True), nullable=True)

    # Expiry
    expires_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    from_agent = relationship("RegisteredAgent", foreign_keys=[from_agent_id], backref="sent_messages")
    to_agent = relationship("RegisteredAgent", foreign_keys=[to_agent_id], backref="received_messages")

    __table_args__ = (
        Index('ix_agent_message_to_delivered', 'to_agent_id', 'delivered'),
        Index('ix_agent_message_correlation', 'correlation_id'),
    )


class SharedContext(Base):
    """Shared context for multi-agent workflows."""
    __tablename__ = "shared_contexts"

    id = Column(Integer, primary_key=True, index=True)
    context_id = Column(String, unique=True, index=True, nullable=False)  # UUID

    # Ownership
    owner_agent_id = Column(Integer, ForeignKey("registered_agents.id"), nullable=True, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)

    # Context data
    data = Column(JSON, nullable=False)  # Context key-value store
    schema = Column(JSON, nullable=True)  # Expected schema for validation

    # Access control
    read_access_agent_ids = Column(JSON, nullable=True)  # List of agent IDs with read access
    write_access_agent_ids = Column(JSON, nullable=True)  # List of agent IDs with write access
    public_read = Column(Boolean, default=False)
    public_write = Column(Boolean, default=False)

    # Versioning
    version = Column(Integer, default=1)
    previous_version_id = Column(Integer, ForeignKey("shared_contexts.id"), nullable=True)

    # TTL
    expires_at = Column(DateTime(timezone=True), nullable=True)
    auto_cleanup = Column(Boolean, default=True)

    # Metadata
    description = Column(Text, nullable=True)
    tags = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    owner_agent = relationship("RegisteredAgent", backref="owned_contexts")
    previous_version = relationship("SharedContext", remote_side=[id], backref="next_version")

    __table_args__ = (
        Index('ix_shared_context_expires', 'expires_at'),
    )


class AgentWorkflow(Base):
    """Predefined multi-agent workflows."""
    __tablename__ = "agent_workflows"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(String, unique=True, index=True, nullable=False)  # UUID
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    version = Column(String, default="1.0.0")

    # Workflow definition (DAG)
    steps = Column(JSON, nullable=False)  # List of {step_id, agent_type, task_type, input_mapping, output_mapping, depends_on}
    entry_step_ids = Column(JSON, nullable=True)  # Starting steps
    exit_step_ids = Column(JSON, nullable=True)  # Terminal steps

    # Configuration
    default_priority = Column(SQLEnum(TaskPriority), default=TaskPriority.NORMAL)
    timeout_seconds = Column(Integer, default=3600)
    max_parallel_steps = Column(Integer, default=5)

    # Triggering
    trigger_type = Column(String, nullable=True)  # manual, schedule, event, webhook
    trigger_config = Column(JSON, nullable=True)  # Cron, event filters, etc.

    # Status
    active = Column(Boolean, default=True)
    is_system = Column(Boolean, default=False)  # System-provided workflows

    # Stats
    total_executions = Column(Integer, default=0)
    successful_executions = Column(Integer, default=0)
    failed_executions = Column(Integer, default=0)
    avg_duration_ms = Column(Integer, nullable=True)

    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class WorkflowExecution(Base):
    """Runtime execution of an agent workflow."""
    __tablename__ = "workflow_executions"

    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(String, unique=True, index=True, nullable=False)  # UUID
    workflow_id = Column(Integer, ForeignKey("agent_workflows.id"), index=True, nullable=False)

    # Execution state
    status = Column(String, default="pending")  # pending, running, completed, failed, cancelled
    current_step_ids = Column(JSON, nullable=True)  # Currently executing steps
    completed_step_ids = Column(JSON, nullable=True)  # Completed steps
    failed_step_ids = Column(JSON, nullable=True)  # Failed steps

    # Context
    input_data = Column(JSON, nullable=True)  # Initial input
    output_data = Column(JSON, nullable=True)  # Final output
    shared_context_id = Column(Integer, ForeignKey("shared_contexts.id"), nullable=True, index=True)

    # Error handling
    error_message = Column(Text, nullable=True)
    error_step_id = Column(String, nullable=True)
    retry_count = Column(Integer, default=0)

    # Timing
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)

    # Trigger info
    triggered_by = Column(String, nullable=True)  # manual, schedule, event, webhook
    trigger_data = Column(JSON, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class AgentMetric(Base):
    """Agent performance metrics."""
    __tablename__ = "agent_metrics"

    id = Column(Integer, primary_key=True, index=True)
    agent_id = Column(Integer, ForeignKey("registered_agents.id"), index=True, nullable=False)
    date = Column(DateTime(timezone=True), index=True, nullable=False)  # Daily aggregation

    # Task metrics
    tasks_received = Column(Integer, default=0)
    tasks_completed = Column(Integer, default=0)
    tasks_failed = Column(Integer, default=0)
    tasks_retried = Column(Integer, default=0)

    # Timing
    total_duration_ms = Column(Integer, default=0)
    avg_duration_ms = Column(Float, default=0.0)
    min_duration_ms = Column(Integer, nullable=True)
    max_duration_ms = Column(Integer, nullable=True)

    # Quality
    success_rate = Column(Float, default=0.0)
    quality_score = Column(Float, nullable=True)  # User-rated or auto-evaluated

    # Resource usage
    total_tokens_used = Column(Integer, default=0)
    total_api_calls = Column(Integer, default=0)
    total_cost_usd = Column(Float, default=0.0)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint('agent_id', 'date', name='uq_agent_metric_agent_date'),
    )