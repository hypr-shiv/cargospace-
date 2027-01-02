from typing import ClassVar

from arq import cron
from arq.connections import RedisSettings

from app.core.config import settings
from app.workers.hold_sweeper import expire_stale_holds
from app.workers.lr_jobs import generate_lr_document_job
from app.workers.settlement_jobs import release_due_settlements_job


async def heartbeat(ctx) -> str:
    return "ok"


class WorkerSettings:
    functions: ClassVar[list] = [
        heartbeat,
        expire_stale_holds,
        generate_lr_document_job,
        release_due_settlements_job,
    ]
    cron_jobs: ClassVar[list] = [
        cron(expire_stale_holds, second={0, 30}),
        cron(release_due_settlements_job, minute={0, 15, 30, 45}),
    ]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
