"""Message bus — in-process pub/sub for inter-agent communication."""
from __future__ import annotations

import asyncio
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set

logger = logging.getLogger(__name__)


class Message:
    """Immutable envelope carried through the bus."""

    def __init__(
        self,
        msg_type: str,
        payload: Dict[str, Any],
        from_agent: Optional[str] = None,
        to_agent: Optional[str] = None,
        broadcast: bool = False,
        correlation_id: Optional[str] = None,
        reply_to: Optional[str] = None,
        ttl_seconds: int = 300,
    ):
        self.id = str(uuid.uuid4())
        self.msg_type = msg_type
        self.payload = payload
        self.from_agent = from_agent
        self.to_agent = to_agent
        self.broadcast = broadcast
        self.correlation_id = correlation_id or self.id
        self.reply_to = reply_to
        self.created_at = datetime.now(timezone.utc)
        self.ttl_seconds = ttl_seconds
        self.delivered_to: Set[str] = set()

    @property
    def is_expired(self) -> bool:
        return (datetime.now(timezone.utc) - self.created_at).total_seconds() > self.ttl_seconds


# Handler signature
Handler = Callable[[Message], Awaitable[Any]]


class MessageBus:
    """In-memory publish/subscribe bus for local agent communication."""

    def __init__(self) -> None:
        self._topic_handlers: Dict[str, List[Handler]] = defaultdict(list)
        self._direct_handlers: Dict[str, Handler] = {}
        self._outbox: asyncio.Queue[Message] = asyncio.Queue()
        self._delivered: List[Message] = []
        self._lock = asyncio.Lock()

    # ── Registration ──────────────────────────────────────────────────

    def subscribe(self, topic: str, handler: Handler) -> None:
        """Register an async handler for a topic (broadcast channel)."""
        self._topic_handlers[topic].append(handler)
        logger.debug(f"Subscribed '{handler.__name__}' to topic '{topic}'")

    def unsubscribe(self, topic: str, handler: Handler) -> None:
        if handler in self._topic_handlers.get(topic, []):
            self._topic_handlers[topic].remove(handler)

    def on_direct(self, target_agent: str, handler: Handler) -> None:
        """Register a handler that receives messages addressed to *target_agent*."""
        self._direct_handlers[target_agent] = handler

    def remove_direct(self, target_agent: str) -> None:
        self._direct_handlers.pop(target_agent, None)

    # ── Sending ────────────────────────────────────────────────────────

    async def send(
        self,
        msg_type: str,
        payload: Dict[str, Any],
        *,
        to_agent: Optional[str] = None,
        broadcast: bool = False,
        correlation_id: Optional[str] = None,
        reply_to: Optional[str] = None,
        ttl_seconds: int = 300,
    ) -> Message:
        msg = Message(
            msg_type=msg_type,
            payload=payload,
            to_agent=to_agent,
            broadcast=broadcast,
            correlation_id=correlation_id,
            reply_to=reply_to,
            ttl_seconds=ttl_seconds,
        )
        await self.dispatch(msg)
        return msg

    async def publish(self, topic: str, payload: Dict[str, Any], *, ttl_seconds: int = 300) -> List[Message]:
        """Broadcast a typed message to all subscribers of *topic*."""
        msg = Message(
            msg_type=f"topic:{topic}",
            payload=payload,
            broadcast=True,
            ttl_seconds=ttl_seconds,
        )
        await self.dispatch(msg)
        return [msg]

    async def dispatch(self, msg: Message) -> None:
        """Route a message through appropriate channels and store a copy."""
        if msg.is_expired:
            logger.warning(f"Dropping expired message {msg.id}")
            return

        results: List[Any] = []

        # Topic subscriptions
        if msg.broadcast and not msg.to_agent:
            handlers = list(self._topic_handlers.get(msg.msg_type, []) +
                            self._topic_handlers.get("topic:" + msg.msg_type, []))
            for handler in handlers:
                try:
                    val = handler(msg)
                    if asyncio.iscoroutine(val):
                        results.append(await val)
                except Exception as exc:
                    logger.error(f"Topic handler {handler.__name__} error: {exc}")
            msg.delivered_to.update(f"topic:{h.__name__}" for h in handlers)

        # Direct delivery
        if msg.to_agent:
            handler = self._direct_handlers.get(msg.to_agent)
            if handler:
                try:
                    val = handler(msg)
                    if asyncio.iscoroutine(val):
                        results.append(await val)
                    msg.delivered_to.add(msg.to_agent)
                except Exception as exc:
                    logger.error(f"Direct handler error for {msg.to_agent}: {exc}")

        # Also check topic handlers keyed without prefix for direct msgs
        if msg.to_agent:
            for h in list(self._topic_handlers.get(msg.msg_type, [])):
                try:
                    val = h(msg)
                    if asyncio.iscoroutine(val):
                        results.append(await val)
                    msg.delivered_to.add(h.__name__)
                except Exception as exc:
                    logger.error(f"Handler {h.__name__} error on direct: {exc}")

        async with self._lock:
            self._delivered.append(msg)

        # Push to outbox for background processing / persistence
        try:
            self._outbox.put_nowait(msg)
        except asyncio.QueueFull:
            logger.warning("Message bus outbox full, dropping message")

        return results

    async def drain_outbox(self, limit: int = 100) -> List[Message]:
        """Pull pending messages from the outbox."""
        msgs: List[Message] = []
        while not self._outbox.empty() and len(msgs) < limit:
            try:
                msgs.append(self._outbox.get_nowait())
            except asyncio.QueueEmpty:
                break
        return msgs

    # ── Queries ────────────────────────────────────────────────────────

    def get_delivered_messages(
        self,
        *,
        msg_type: Optional[str] = None,
        from_agent: Optional[str] = None,
        to_agent: Optional[str] = None,
        correlation_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[Message]:
        results = self._delivered
        if msg_type:
            results = [m for m in results if m.msg_type == msg_type]
        if from_agent:
            results = [m for m in results if m.from_agent == from_agent]
        if to_agent:
            results = [m for m in results if m.to_agent == to_agent]
        if correlation_id:
            results = [m for m in results if m.correlation_id == correlation_id]
        return results[-limit:]

    def stats(self) -> Dict[str, Any]:
        return {
            "topics": {t: len(h) for t, h in self._topic_handlers.items()},
            "direct_handlers": list(self._direct_handlers.keys()),
            "delivered_count": len(self._delivered),
            "outbox_size": self._outbox.qsize(),
        }
