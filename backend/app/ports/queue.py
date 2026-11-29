from collections.abc import Awaitable, Callable
from typing import Protocol
import uuid


class TaskQueuePort(Protocol):
    async def enqueue(
        self,
        *,
        job_type: str,
        entity_id: uuid.UUID,
        handler: Callable[[], Awaitable[None]],
    ) -> uuid.UUID: ...
