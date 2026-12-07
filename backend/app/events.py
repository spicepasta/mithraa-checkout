"""Structured event bus that feeds the "under the hood" log pane.

Every role emits typed events. Live subscribers get them over SSE, and each
run is appended to ``runs/<run_id>.jsonl`` so it can be replayed on the
static site with its original timing.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, AsyncIterator

logger = logging.getLogger(__name__)


class Lane(str, Enum):
    """Swimlane columns in the log pane, one per AP2 role."""

    SHOPPING_AGENT = "shopping_agent"
    MERCHANT = "merchant"
    CREDENTIAL_PROVIDER = "credential_provider"
    PROCESSOR = "processor"
    TRUSTED_SURFACE = "trusted_surface"
    SYSTEM = "system"


class Kind(str, Enum):
    LLM_CALL = "llm.call"
    TOOL_CALL = "tool.call"
    TOOL_RESULT = "tool.result"
    JWT_SIGN = "jwt.sign"
    JWT_VERIFY = "jwt.verify"
    HASH_LINK = "hash.link"
    CONSTRAINT_CHECK = "constraint.check"
    RECEIPT = "receipt"
    APPROVAL = "approval"
    INFO = "info"
    USER_MESSAGE = "user.message"
    AGENT_MESSAGE = "agent.message"
    ERROR = "error"


@dataclass(frozen=True)
class Event:
    seq: int
    ts: float
    run_id: str
    lane: Lane
    kind: Kind
    summary: str  # plain-English line for the Narrative view
    data: dict[str, Any] = field(default_factory=dict)  # Raw view payload

    def to_json(self) -> str:
        d = asdict(self)
        d["lane"] = self.lane.value
        d["kind"] = self.kind.value
        return json.dumps(d, default=str)


class EventBus:
    def __init__(self, runs_dir: Path | None = None, history_limit: int = 2000) -> None:
        self._runs_dir = runs_dir
        self._history: list[Event] = []
        self._history_limit = history_limit
        self._subscribers: set[asyncio.Queue[Event]] = set()
        self._seq = 0

    @property
    def history(self) -> tuple[Event, ...]:
        return tuple(self._history)

    def emit(
        self,
        run_id: str,
        lane: Lane,
        kind: Kind,
        summary: str,
        data: dict[str, Any] | None = None,
    ) -> Event:
        self._seq += 1
        event = Event(
            seq=self._seq,
            ts=time.time(),
            run_id=run_id,
            lane=lane,
            kind=kind,
            summary=summary,
            data=dict(data or {}),
        )
        self._history = [*self._history, event][-self._history_limit :]
        for queue in tuple(self._subscribers):
            queue.put_nowait(event)
        self._persist(event)
        return event

    def _persist(self, event: Event) -> None:
        if self._runs_dir is None:
            return
        try:
            self._runs_dir.mkdir(parents=True, exist_ok=True)
            path = self._runs_dir / f"{event.run_id}.jsonl"
            with path.open("a", encoding="utf-8") as fh:
                fh.write(event.to_json() + "\n")
        except OSError:
            logger.warning("could not persist event seq=%s", event.seq, exc_info=True)

    async def subscribe(self, replay_history: bool = True) -> AsyncIterator[Event]:
        queue: asyncio.Queue[Event] = asyncio.Queue()
        if replay_history:
            for event in self._history:
                queue.put_nowait(event)
        self._subscribers.add(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers.discard(queue)
