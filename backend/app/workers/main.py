from typing import ClassVar

from arq import cron
from arq.connections import RedisSettings

from app.core.config import settings
from app.workers.hold_sweeper import expire_stale_holds


async def heartbeat(ctx) -> str:
    return "ok"


class WorkerSettings:
    functions: ClassVar[list] = [heartbeat, expire_stale_holds]
    cron_jobs: ClassVar[list] = [cron(expire_stale_holds, second={0, 30})]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL)
