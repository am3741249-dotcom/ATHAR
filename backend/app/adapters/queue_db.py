import asyncio
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.plans.models import BackgroundJob


class DBTaskQueueAdapter:
    """Lightweight DB-tracked async job runner for Phase 1-4 (swappable with Redis/ARQ)."""

    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        self.session_maker = session_maker
        self._tasks: set[asyncio.Task] = set()

    async def create_job_record(self, db: AsyncSession, job_type: str, entity_id: uuid.UUID) -> BackgroundJob:
        job = BackgroundJob(job_type=job_type, entity_id=entity_id, status="queued")
        db.add(job)
        await db.flush()
        return job

    def schedule_background(
        self,
        *,
        job_id: uuid.UUID,
        handler: Callable[[], Awaitable[None]],
    ) -> None:
        async def _runner() -> None:
            async with self.session_maker() as db:
                job = await db.get(BackgroundJob, job_id)
                if job:
                    job.status = "running"
                    job.attempts += 1
                    await db.commit()
            try:
                await handler()
                async with self.session_maker() as db:
                    job = await db.get(BackgroundJob, job_id)
                    if job:
                        job.status = "succeeded"
                        job.finished_at = datetime.now(timezone.utc)
                        await db.commit()
            except Exception as exc:
                async with self.session_maker() as db:
                    job = await db.get(BackgroundJob, job_id)
                    if job:
                        job.status = "failed"
                        job.last_error = str(exc)[:1000]
                        job.finished_at = datetime.now(timezone.utc)
                        await db.commit()

        task = asyncio.create_task(_runner())
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
