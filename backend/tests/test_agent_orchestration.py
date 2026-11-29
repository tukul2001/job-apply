"""Tests for Agent Orchestration Framework."""
import pytest
from datetime import datetime, timezone
from typing import Dict, Any

from app.agents.base import BaseAgent, AgentState, AgentEvent
from app.agents.message_bus import MessageBus, Message
from app.agents.registry import AgentRegistry
from app.services.agent_orchestration.service import OrchestratorService
from app.schemas.agent_orchestration import AgentTaskCreate, SharedContextCreate
from tests.utils import assert_response_ok


class DummyAgent(BaseAgent):
    """Dummy agent implementation for testing."""

    def __init__(self, agent_id: str = "dummy_1", name: str = "Dummy Agent"):
        super().__init__(
            agent_id=agent_id,
            name=name,
            capabilities=["test_capability"],
            supported_task_types=["test_task"],
        )
        self.handled_tasks = []

    async def handle_task(
        self,
        task_id: str,
        task_type: str,
        input_data: Dict[str, Any],
        context: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        self.handled_tasks.append(task_id)
        if input_data.get("should_fail"):
            raise ValueError("Task failed as requested")
        return {"output_key": "output_val", "input_received": input_data}


class TestBaseAgent:
    """Test BaseAgent lifecycle and execution."""

    @pytest.mark.asyncio
    async def test_agent_lifecycle(self):
        agent = DummyAgent()
        assert agent.state == AgentState.PENDING

        await agent.start()
        assert agent.state == AgentState.RUNNING

        await agent.stop()
        assert agent.state == AgentState.STOPPED

    @pytest.mark.asyncio
    async def test_agent_execute_task_success(self):
        agent = DummyAgent()
        await agent.start()

        res = await agent.execute_task("t1", "test_task", {"foo": "bar"})
        assert res["status"] == "completed"
        assert res["output"]["input_received"] == {"foo": "bar"}
        assert agent.tasks_completed == 1

    @pytest.mark.asyncio
    async def test_agent_execute_task_failure(self):
        agent = DummyAgent()
        agent.retry_policy = {"max_retries": 1, "backoff_factor": 0.01, "max_backoff": 0.1}
        await agent.start()

        res = await agent.execute_task("t2", "test_task", {"should_fail": True})
        assert res["status"] == "failed"
        assert "ValueError" in res["error"]
        assert agent.tasks_failed == 1

    @pytest.mark.asyncio
    async def test_agent_can_handle(self):
        agent = DummyAgent()
        assert agent.can_handle("test_task")
        assert agent.can_handle("test_task", ["test_capability"])
        assert not agent.can_handle("unknown_task")
        assert not agent.can_handle("test_task", ["missing_cap"])


class TestMessageBus:
    """Test MessageBus pub/sub and direct messaging."""

    @pytest.mark.asyncio
    async def test_bus_publish_subscribe(self):
        bus = MessageBus()
        received = []

        async def handler(msg: Message):
            received.append(msg)

        bus.subscribe("topic:test_topic", handler)
        await bus.publish("test_topic", {"data": 123})

        assert len(received) == 1
        assert received[0].payload == {"data": 123}

    @pytest.mark.asyncio
    async def test_bus_direct_message(self):
        bus = MessageBus()
        received = []

        async def handler(msg: Message):
            received.append(msg)

        bus.on_direct("target_agent", handler)
        await bus.send("direct_msg", {"hello": "world"}, to_agent="target_agent")

        assert len(received) == 1
        assert received[0].payload == {"hello": "world"}


class TestAgentRegistry:
    """Test AgentRegistry registration and discovery."""

    def test_register_and_find(self):
        bus = MessageBus()
        registry = AgentRegistry(bus)
        agent = DummyAgent("a1", "Agent 1")

        registry.register(agent)
        assert registry.get("a1") is not None

        found = registry.find_agents(task_type="test_task")
        assert len(found) == 1

        best = registry.pick_best("test_task")
        assert best is not None
        assert best.agent_id == "a1"


class TestOrchestrationService:
    """Test OrchestratorService end-to-end task workflow."""

    @pytest.mark.asyncio
    async def test_create_and_dispatch_task(self, db_session):
        bus = MessageBus()
        registry = AgentRegistry(bus)
        agent = DummyAgent("worker_1", "Worker Agent")
        registry.register(agent)
        await agent.start()

        orch = OrchestratorService(db_session, registry, bus)

        payload = AgentTaskCreate(
            task_type="test_task",
            name="Test Task",
            input_data={"param": 42},
        )
        task = await orch.create_task(payload)
        assert task.id is not None
        assert task.status.value == "pending"

        dispatch_res = await orch.dispatch_task(task.id)
        assert "error" not in dispatch_res

        # Allow async task worker to finish
        import asyncio
        await asyncio.sleep(0.1)

        updated_task = orch.get_task(task.id)
        assert updated_task.status.value == "completed"
        assert updated_task.output_data == {"output_key": "output_val", "input_received": {"param": 42}}


class TestOrchestrationEndpoints:
    """Test API endpoints for orchestration."""

    def test_queue_stats_endpoint(self, client, auth_headers):
        res = client.get("/api/v1/orchestration/queue/stats", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert "pending" in data

    def test_list_agents_endpoint(self, client, auth_headers):
        res = client.get("/api/v1/orchestration/agents", headers=auth_headers)
        assert_response_ok(res)
        data = res.json()
        assert isinstance(data, list)
